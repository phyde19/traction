"""
Document CRUD operations and business logic.

This module provides high-level operations for managing documents
including creation, retrieval, updates, and deletion. It bridges
the gap between raw database models and application logic.
"""

import logging
from pathlib import Path
from typing import List, Optional, Dict, Any, Set
from dataclasses import dataclass

from .database import DatabaseManager, Document, Label, DocumentLabel
from .file_manager import FileManager, ManagedFileResult, FileAnalysisError, FileOperationError

logger = logging.getLogger(__name__)


@dataclass
class DocumentCreateRequest:
    """Request data for creating a new document."""
    source_path: Path
    notes: Optional[str] = None
    labels: Optional[List[str]] = None
    requires_ocr: str = 'unknown'
    has_visual_elements: str = 'unknown'
    content_complexity: str = 'unknown'


@dataclass
class DocumentUpdateRequest:
    """Request data for updating document metadata."""
    notes: Optional[str] = None
    labels: Optional[List[str]] = None
    requires_ocr: Optional[str] = None
    has_visual_elements: Optional[str] = None
    content_complexity: Optional[str] = None


@dataclass
class DocumentInfo:
    """Complete document information for display/export."""
    id: int
    filename: str
    filepath: str
    original_path: Optional[str]
    file_extension: str
    mime_type: str
    file_type: str
    file_size: int
    checksum: str
    created_at: str
    updated_at: str
    notes: Optional[str]
    requires_ocr: str
    has_visual_elements: str
    content_complexity: str
    labels: List[str]
    
    @property
    def has_extension_mismatch(self) -> bool:
        """Check if file extension doesn't match MIME type."""
        from .file_manager import MIME_TO_EXTENSIONS
        expected_extensions = MIME_TO_EXTENSIONS.get(self.mime_type, set())
        return self.file_extension.lower() not in expected_extensions


class DocumentService:
    """
    High-level document management operations.
    
    Provides business logic layer that coordinates between database
    operations and file management. Handles transaction management
    and error recovery.
    """

    def __init__(self, db_manager: DatabaseManager, file_manager: FileManager):
        self.db = db_manager
        self.files = file_manager

    def create_document(self, request: DocumentCreateRequest) -> DocumentInfo:
        """
        Add a new document to the system.
        
        This operation is transactional - if any step fails, changes
        are rolled back and managed files are cleaned up.
        
        Args:
            request: Document creation parameters
            
        Returns:
            DocumentInfo for the created document
            
        Raises:
            DocumentServiceError: If creation fails
        """
        managed_result = None
        
        try:
            # Step 1: Copy file to managed storage
            managed_result = self.files.copy_to_managed_storage(request.source_path)
            
            # Step 2: Create database record
            with self.db.get_session() as session:
                # Create document record
                document = Document(
                    filename=managed_result.file_analysis.filename,
                    filepath=str(managed_result.managed_path),
                    original_path=str(request.source_path),
                    file_extension=managed_result.file_analysis.file_extension,
                    mime_type=managed_result.file_analysis.mime_type,
                    file_type=managed_result.file_analysis.file_type,
                    file_size=managed_result.file_analysis.file_size,
                    checksum=managed_result.file_analysis.checksum,
                    notes=request.notes,
                    requires_ocr=request.requires_ocr,
                    has_visual_elements=request.has_visual_elements,
                    content_complexity=request.content_complexity
                )
                
                session.add(document)
                session.flush()  # Get the ID
                
                # Add labels if provided
                if request.labels:
                    self._add_labels_to_document(session, document, request.labels)
                
                # Session commit happens in context manager
                document_id = document.id

            logger.info(f"Created document {document_id}: {managed_result.managed_path}")
            
            # Return complete document info
            return self.get_document(document_id)

        except Exception as e:
            # Cleanup: remove managed file if database operation failed
            if managed_result and managed_result.managed_path.exists():
                try:
                    managed_result.managed_path.unlink()
                    logger.info(f"Cleaned up managed file: {managed_result.managed_path}")
                except Exception as cleanup_error:
                    logger.error(f"Failed to cleanup managed file: {cleanup_error}")
            
            logger.error(f"Document creation failed for {request.source_path}: {e}")
            raise DocumentServiceError(f"Failed to create document: {e}") from e

    def get_document(self, document_id: int) -> DocumentInfo:
        """
        Retrieve complete document information by ID.
        
        Args:
            document_id: Document ID to retrieve
            
        Returns:
            DocumentInfo with all metadata and labels
            
        Raises:
            DocumentNotFoundError: If document doesn't exist
        """
        try:
            with self.db.get_session() as session:
                document = session.query(Document).filter(Document.id == document_id).first()
                
                if not document:
                    raise DocumentNotFoundError(f"Document {document_id} not found")
                
                return self._document_to_info(document)

        except DocumentNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to retrieve document {document_id}: {e}")
            raise DocumentServiceError(f"Failed to retrieve document: {e}") from e

    def list_documents(self, limit: Optional[int] = None, offset: int = 0) -> List[DocumentInfo]:
        """
        List documents with optional pagination.
        
        Args:
            limit: Maximum number of documents to return
            offset: Number of documents to skip
            
        Returns:
            List of DocumentInfo objects
        """
        try:
            with self.db.get_session() as session:
                query = session.query(Document).order_by(Document.created_at.desc())
                
                if offset > 0:
                    query = query.offset(offset)
                if limit:
                    query = query.limit(limit)
                    
                documents = query.all()
                return [self._document_to_info(doc) for doc in documents]

        except Exception as e:
            logger.error(f"Failed to list documents: {e}")
            raise DocumentServiceError(f"Failed to list documents: {e}") from e

    def update_document(self, document_id: int, request: DocumentUpdateRequest) -> DocumentInfo:
        """
        Update document metadata.
        
        Args:
            document_id: Document ID to update
            request: Update parameters
            
        Returns:
            Updated DocumentInfo
            
        Raises:
            DocumentNotFoundError: If document doesn't exist
        """
        try:
            with self.db.get_session() as session:
                document = session.query(Document).filter(Document.id == document_id).first()
                
                if not document:
                    raise DocumentNotFoundError(f"Document {document_id} not found")

                # Update fields if provided
                if request.notes is not None:
                    document.notes = request.notes
                if request.requires_ocr is not None:
                    document.requires_ocr = request.requires_ocr
                if request.has_visual_elements is not None:
                    document.has_visual_elements = request.has_visual_elements
                if request.content_complexity is not None:
                    document.content_complexity = request.content_complexity

                # Handle label updates
                if request.labels is not None:
                    # Remove existing labels
                    session.query(DocumentLabel).filter(DocumentLabel.document_id == document_id).delete()
                    # Add new labels
                    self._add_labels_to_document(session, document, request.labels)

                # Session commit happens in context manager
                
            logger.info(f"Updated document {document_id}")
            return self.get_document(document_id)

        except DocumentNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to update document {document_id}: {e}")
            raise DocumentServiceError(f"Failed to update document: {e}") from e

    def delete_document(self, document_id: int, remove_file: bool = True) -> None:
        """
        Delete document and optionally remove managed file.
        
        Args:
            document_id: Document ID to delete
            remove_file: Whether to delete the managed file
            
        Raises:
            DocumentNotFoundError: If document doesn't exist
        """
        try:
            with self.db.get_session() as session:
                document = session.query(Document).filter(Document.id == document_id).first()
                
                if not document:
                    raise DocumentNotFoundError(f"Document {document_id} not found")
                
                filepath = Path(document.filepath)
                
                # Delete database record (cascades to labels)
                session.delete(document)
                # Session commit happens in context manager
            
            # Remove managed file if requested
            if remove_file and filepath.exists():
                try:
                    filepath.unlink()
                    logger.info(f"Removed managed file: {filepath}")
                except Exception as file_error:
                    logger.warning(f"Failed to remove file {filepath}: {file_error}")
            
            logger.info(f"Deleted document {document_id}")

        except DocumentNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to delete document {document_id}: {e}")
            raise DocumentServiceError(f"Failed to delete document: {e}") from e

    def add_label(self, document_id: int, label_name: str) -> DocumentInfo:
        """Add a label to a document."""
        try:
            with self.db.get_session() as session:
                document = session.query(Document).filter(Document.id == document_id).first()
                if not document:
                    raise DocumentNotFoundError(f"Document {document_id} not found")
                
                self._add_labels_to_document(session, document, [label_name])
                
            return self.get_document(document_id)
            
        except DocumentNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to add label to document {document_id}: {e}")
            raise DocumentServiceError(f"Failed to add label: {e}") from e

    def remove_label(self, document_id: int, label_name: str) -> DocumentInfo:
        """Remove a label from a document."""
        try:
            with self.db.get_session() as session:
                # Find the label
                label = session.query(Label).filter(Label.name == label_name).first()
                if not label:
                    raise DocumentServiceError(f"Label '{label_name}' not found")
                
                # Remove the relationship
                session.query(DocumentLabel).filter(
                    DocumentLabel.document_id == document_id,
                    DocumentLabel.label_id == label.id
                ).delete()
                
            return self.get_document(document_id)
            
        except Exception as e:
            logger.error(f"Failed to remove label from document {document_id}: {e}")
            raise DocumentServiceError(f"Failed to remove label: {e}") from e

    def get_all_labels(self) -> List[str]:
        """Get all labels in the system."""
        try:
            with self.db.get_session() as session:
                labels = session.query(Label).order_by(Label.name).all()
                return [label.name for label in labels]
        except Exception as e:
            logger.error(f"Failed to retrieve labels: {e}")
            raise DocumentServiceError(f"Failed to retrieve labels: {e}") from e

    def validate_document_files(self) -> Dict[str, Any]:
        """
        Validate all managed files against database records.
        
        Returns:
            Validation report with statistics and issues
        """
        issues = {
            'missing_files': [],
            'checksum_mismatches': [],
            'orphaned_files': [],
            'extension_mismatches': []
        }
        
        try:
            with self.db.get_session() as session:
                documents = session.query(Document).all()
                
                db_files = set()
                for doc in documents:
                    filepath = Path(doc.filepath)
                    db_files.add(filepath)
                    
                    # Check if file exists
                    if not filepath.exists():
                        issues['missing_files'].append({
                            'id': doc.id,
                            'filepath': str(filepath),
                            'filename': doc.filename
                        })
                        continue
                    
                    # Validate checksum
                    if not self.files.analyzer.validate_file_integrity(filepath, doc.checksum):
                        issues['checksum_mismatches'].append({
                            'id': doc.id,
                            'filepath': str(filepath),
                            'filename': doc.filename
                        })
                    
                    # Check extension mismatch
                    doc_info = self._document_to_info(doc)
                    if doc_info.has_extension_mismatch:
                        issues['extension_mismatches'].append({
                            'id': doc.id,
                            'filepath': str(filepath),
                            'filename': doc.filename,
                            'extension': doc.file_extension,
                            'mime_type': doc.mime_type
                        })
                
                # Check for orphaned files
                managed_dirs = self.files.get_managed_directories()
                for type_dir in managed_dirs.values():
                    for filepath in type_dir.rglob('*'):
                        if filepath.is_file() and filepath not in db_files:
                            issues['orphaned_files'].append(str(filepath))
                
            return {
                'total_documents': len(documents),
                'missing_files': len(issues['missing_files']),
                'checksum_mismatches': len(issues['checksum_mismatches']),
                'orphaned_files': len(issues['orphaned_files']),
                'extension_mismatches': len(issues['extension_mismatches']),
                'issues': issues
            }
            
        except Exception as e:
            logger.error(f"File validation failed: {e}")
            raise DocumentServiceError(f"File validation failed: {e}") from e

    def _add_labels_to_document(self, session, document: Document, label_names: List[str]) -> None:
        """Helper to add labels to a document within a session."""
        for label_name in label_names:
            if not label_name.strip():
                continue
                
            # Get or create label
            label = session.query(Label).filter(Label.name == label_name).first()
            if not label:
                label = Label(name=label_name)
                session.add(label)
                session.flush()  # Get the ID
            
            # Check if relationship already exists
            existing = session.query(DocumentLabel).filter(
                DocumentLabel.document_id == document.id,
                DocumentLabel.label_id == label.id
            ).first()
            
            if not existing:
                doc_label = DocumentLabel(document_id=document.id, label_id=label.id)
                session.add(doc_label)

    def _document_to_info(self, document: Document) -> DocumentInfo:
        """Convert database Document to DocumentInfo."""
        # Get labels
        labels = [dl.label.name for dl in document.labels]
        
        return DocumentInfo(
            id=document.id,
            filename=document.filename,
            filepath=document.filepath,
            original_path=document.original_path,
            file_extension=document.file_extension or '',
            mime_type=document.mime_type or '',
            file_type=document.file_type or '',
            file_size=document.file_size or 0,
            checksum=document.checksum or '',
            created_at=document.created_at.isoformat() if document.created_at else '',
            updated_at=document.updated_at.isoformat() if document.updated_at else '',
            notes=document.notes,
            requires_ocr=document.requires_ocr,
            has_visual_elements=document.has_visual_elements,
            content_complexity=document.content_complexity,
            labels=sorted(labels)
        )


class DocumentServiceError(Exception):
    """Document service operation errors."""
    pass


class DocumentNotFoundError(DocumentServiceError):
    """Document not found in database."""
    pass