"""
Integration tests for the complete document service workflow.

These tests verify that all components work together correctly
using real files and end-to-end operations.
"""

import pytest
import tempfile
from pathlib import Path

from rag_docs.core.database import create_database_manager
from rag_docs.core.file_manager import FileManager, get_default_storage_path
from rag_docs.core.document import (
    DocumentService, 
    DocumentCreateRequest, 
    DocumentUpdateRequest,
    DocumentServiceError,
    DocumentNotFoundError
)


@pytest.fixture
def temp_workspace():
    """Create a temporary workspace for testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        workspace = Path(temp_dir)
        
        # Create subdirectories
        db_dir = workspace / "db"
        storage_dir = workspace / "test_documents"
        test_files_dir = workspace / "test_files"
        
        db_dir.mkdir()
        storage_dir.mkdir()
        test_files_dir.mkdir()
        
        yield {
            'workspace': workspace,
            'db_path': db_dir / "test.db",
            'storage_path': storage_dir,
            'test_files_path': test_files_dir
        }


@pytest.fixture
def sample_files(temp_workspace):
    """Create sample test files."""
    test_files_dir = temp_workspace['test_files_path']
    
    files = {}
    
    # Create a simple text file
    txt_file = test_files_dir / "sample.txt"
    txt_file.write_text("This is a sample text file for testing.")
    files['txt'] = txt_file
    
    # Create a JSON file
    json_file = test_files_dir / "data.json"
    json_file.write_text('{"test": "data", "number": 42}')
    files['json'] = json_file
    
    # Create a fake PDF (just some binary data)
    pdf_file = test_files_dir / "document.pdf"
    pdf_file.write_bytes(b'%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\nxref\n0 1\n0000000000 65535 f \ntrailer\n<<\n/Size 1\n/Root 1 0 R\n>>\nstartxref\n0\n%%EOF')
    files['pdf'] = pdf_file
    
    return files


@pytest.fixture
def document_service(temp_workspace):
    """Create a document service with temporary database and storage."""
    # Initialize database
    db_manager = create_database_manager(temp_workspace['db_path'])
    db_manager.initialize()
    
    # Initialize file manager
    file_manager = FileManager(temp_workspace['storage_path'])
    
    # Create service
    service = DocumentService(db_manager, file_manager)
    
    return service


class TestDocumentServiceIntegration:
    """Integration tests for document service."""

    def test_create_document_complete_workflow(self, document_service, sample_files):
        """Test complete document creation workflow."""
        # Create document
        request = DocumentCreateRequest(
            source_path=sample_files['txt'],
            notes="Test text document",
            labels=["test", "sample"],
            requires_ocr="no",
            has_visual_elements="no",
            content_complexity="simple"
        )
        
        doc_info = document_service.create_document(request)
        
        # Verify document was created
        assert doc_info.id > 0
        assert doc_info.filename == "sample.txt"
        assert doc_info.file_type == "txt"
        assert doc_info.mime_type == "text/plain"
        assert doc_info.notes == "Test text document"
        assert doc_info.requires_ocr == "no"
        assert set(doc_info.labels) == {"test", "sample"}
        
        # Verify file was copied to managed storage
        managed_path = Path(doc_info.filepath)
        assert managed_path.exists()
        assert managed_path.read_text() == "This is a sample text file for testing."

    def test_create_multiple_documents_different_types(self, document_service, sample_files):
        """Test creating documents of different file types."""
        documents = []
        
        # Create text document
        txt_request = DocumentCreateRequest(
            source_path=sample_files['txt'],
            labels=["text"]
        )
        txt_doc = document_service.create_document(txt_request)
        documents.append(txt_doc)
        
        # Create JSON document
        json_request = DocumentCreateRequest(
            source_path=sample_files['json'],
            labels=["data", "json"]
        )
        json_doc = document_service.create_document(json_request)
        documents.append(json_doc)
        
        # Create PDF document
        pdf_request = DocumentCreateRequest(
            source_path=sample_files['pdf'],
            labels=["pdf", "document"]
        )
        pdf_doc = document_service.create_document(pdf_request)
        documents.append(pdf_doc)
        
        # Verify all documents were created
        assert len(documents) == 3
        assert {doc.file_type for doc in documents} == {"txt", "json", "pdf"}
        
        # Verify they're organized in different directories
        paths = [Path(doc.filepath) for doc in documents]
        directories = {path.parent.name for path in paths}
        assert directories == {"txt", "json", "pdf"}

    def test_duplicate_filename_handling(self, document_service, sample_files):
        """Test that duplicate filenames are handled correctly."""
        # Create first document
        request1 = DocumentCreateRequest(
            source_path=sample_files['txt'],
            labels=["first"]
        )
        doc1 = document_service.create_document(request1)
        
        # Create second document with same filename
        request2 = DocumentCreateRequest(
            source_path=sample_files['txt'],
            labels=["second"]
        )
        doc2 = document_service.create_document(request2)
        
        # Both should exist but with different managed paths
        assert doc1.filename == "sample.txt"
        assert doc2.filename == "sample.txt"
        assert doc1.filepath != doc2.filepath
        
        # Both files should exist
        assert Path(doc1.filepath).exists()
        assert Path(doc2.filepath).exists()

    def test_document_retrieval_and_listing(self, document_service, sample_files):
        """Test document retrieval operations."""
        # Create some documents
        docs = []
        for name, path in sample_files.items():
            request = DocumentCreateRequest(
                source_path=path,
                labels=[name]
            )
            doc = document_service.create_document(request)
            docs.append(doc)
        
        # Test get_document
        retrieved = document_service.get_document(docs[0].id)
        assert retrieved.id == docs[0].id
        assert retrieved.filename == docs[0].filename
        
        # Test list_documents
        all_docs = document_service.list_documents()
        assert len(all_docs) == len(docs)
        
        # Test pagination
        limited = document_service.list_documents(limit=2)
        assert len(limited) == 2

    def test_document_update_operations(self, document_service, sample_files):
        """Test document metadata updates."""
        # Create document
        request = DocumentCreateRequest(
            source_path=sample_files['txt'],
            notes="Original notes",
            labels=["original"],
            requires_ocr="unknown"
        )
        doc = document_service.create_document(request)
        
        # Update document
        update_request = DocumentUpdateRequest(
            notes="Updated notes",
            labels=["updated", "modified"],
            requires_ocr="no",
            content_complexity="simple"
        )
        updated_doc = document_service.update_document(doc.id, update_request)
        
        # Verify updates
        assert updated_doc.notes == "Updated notes"
        assert set(updated_doc.labels) == {"updated", "modified"}
        assert updated_doc.requires_ocr == "no"
        assert updated_doc.content_complexity == "simple"

    def test_label_management(self, document_service, sample_files):
        """Test adding and removing labels."""
        # Create document
        request = DocumentCreateRequest(
            source_path=sample_files['txt'],
            labels=["initial"]
        )
        doc = document_service.create_document(request)
        
        # Add label
        doc = document_service.add_label(doc.id, "added")
        assert set(doc.labels) == {"initial", "added"}
        
        # Remove label
        doc = document_service.remove_label(doc.id, "initial")
        assert set(doc.labels) == {"added"}
        
        # Check all labels in system
        all_labels = document_service.get_all_labels()
        assert "added" in all_labels

    def test_document_deletion(self, document_service, sample_files):
        """Test document deletion with file cleanup."""
        # Create document
        request = DocumentCreateRequest(
            source_path=sample_files['txt'],
            labels=["to_delete"]
        )
        doc = document_service.create_document(request)
        
        managed_path = Path(doc.filepath)
        assert managed_path.exists()
        
        # Delete document
        document_service.delete_document(doc.id, remove_file=True)
        
        # Verify document is gone from database
        with pytest.raises(DocumentNotFoundError):
            document_service.get_document(doc.id)
        
        # Verify managed file is removed
        assert not managed_path.exists()

    def test_file_validation(self, document_service, sample_files):
        """Test file integrity validation."""
        # Create documents
        docs = []
        for path in sample_files.values():
            request = DocumentCreateRequest(source_path=path)
            doc = document_service.create_document(request)
            docs.append(doc)
        
        # Run validation
        report = document_service.validate_document_files()
        
        # Should be no issues initially
        assert report['missing_files'] == 0
        assert report['checksum_mismatches'] == 0
        assert report['total_documents'] == len(docs)
        
        # Corrupt a file
        corrupted_path = Path(docs[0].filepath)
        original_content = corrupted_path.read_bytes()
        corrupted_path.write_bytes(b"corrupted content")
        
        # Run validation again
        report = document_service.validate_document_files()
        assert report['checksum_mismatches'] == 1
        
        # Restore file
        corrupted_path.write_bytes(original_content)

    def test_error_handling_invalid_source_file(self, document_service):
        """Test error handling for invalid source files."""
        request = DocumentCreateRequest(
            source_path=Path("/nonexistent/file.txt")
        )
        
        with pytest.raises(DocumentServiceError):
            document_service.create_document(request)

    def test_error_handling_nonexistent_document(self, document_service):
        """Test error handling for nonexistent documents."""
        with pytest.raises(DocumentNotFoundError):
            document_service.get_document(99999)
        
        with pytest.raises(DocumentNotFoundError):
            document_service.update_document(99999, DocumentUpdateRequest())
        
        with pytest.raises(DocumentNotFoundError):
            document_service.delete_document(99999)


class TestFileManagerIntegration:
    """Integration tests specifically for file management."""

    def test_mime_type_detection_accuracy(self, temp_workspace, sample_files):
        """Test MIME type detection with real files."""
        file_manager = FileManager(temp_workspace['storage_path'])
        
        # Test text file
        txt_analysis = file_manager.analyzer.analyze_file(sample_files['txt'])
        assert txt_analysis.mime_type == "text/plain"
        assert txt_analysis.file_type == "txt"
        
        # Test JSON file  
        json_analysis = file_manager.analyzer.analyze_file(sample_files['json'])
        assert json_analysis.mime_type == "application/json"
        assert txt_analysis.file_type == "txt"  # Should detect as text, not json for simple case
        
        # Test PDF file
        pdf_analysis = file_manager.analyzer.analyze_file(sample_files['pdf'])
        assert pdf_analysis.mime_type == "application/pdf"
        assert pdf_analysis.file_type == "pdf"

    def test_checksum_consistency(self, temp_workspace, sample_files):
        """Test that checksum calculation is consistent."""
        file_manager = FileManager(temp_workspace['storage_path'])
        
        # Analyze same file multiple times
        analysis1 = file_manager.analyzer.analyze_file(sample_files['txt'])
        analysis2 = file_manager.analyzer.analyze_file(sample_files['txt'])
        
        assert analysis1.checksum == analysis2.checksum
        
        # Verify integrity check works
        is_valid = file_manager.analyzer.validate_file_integrity(
            sample_files['txt'], 
            analysis1.checksum
        )
        assert is_valid is True