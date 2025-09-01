"""
File operations, MIME type detection, and document analysis.

This module handles all file system operations including copying files
to managed locations, detecting MIME types, calculating checksums,
and organizing files by type.
"""

import hashlib
import shutil
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

import magic

logger = logging.getLogger(__name__)


@dataclass
class FileAnalysis:
    """Results of file analysis including auto-detected metadata."""
    filename: str
    file_extension: str
    mime_type: str
    file_type: str
    file_size: int
    checksum: str
    analysis_timestamp: datetime

    @property
    def has_extension_mismatch(self) -> bool:
        """Check if file extension doesn't match detected MIME type."""
        expected_extensions = MIME_TO_EXTENSIONS.get(self.mime_type, set())
        return self.file_extension.lower() not in expected_extensions


@dataclass  
class ManagedFileResult:
    """Result of copying a file to managed storage."""
    source_path: Path
    managed_path: Path
    file_analysis: FileAnalysis
    was_renamed: bool = False
    original_name: Optional[str] = None


# MIME type to file extension mapping
MIME_TO_TYPE = {
    # Documents
    'application/pdf': 'pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
    'application/msword': 'doc',
    'application/vnd.ms-excel': 'xls',
    'application/vnd.ms-powerpoint': 'ppt',
    'application/rtf': 'rtf',
    
    # Text formats
    'text/plain': 'txt',
    'text/markdown': 'md',
    'text/html': 'html',
    'text/css': 'css',
    'text/csv': 'csv',
    'application/json': 'json',
    'application/xml': 'xml',
    'text/xml': 'xml',
    
    # Images  
    'image/jpeg': 'jpg',
    'image/png': 'png',
    'image/gif': 'gif',
    'image/bmp': 'bmp',
    'image/tiff': 'tiff',
    'image/webp': 'webp',
    
    # Email
    'message/rfc822': 'eml',
    
    # Archives (for completeness)
    'application/zip': 'zip',
    'application/x-tar': 'tar',
    'application/gzip': 'gz',
}

# Reverse mapping for extension validation
MIME_TO_EXTENSIONS = {}
for mime, ext in MIME_TO_TYPE.items():
    if mime not in MIME_TO_EXTENSIONS:
        MIME_TO_EXTENSIONS[mime] = set()
    MIME_TO_EXTENSIONS[mime].add(f'.{ext}')

# Add common alternative extensions
MIME_TO_EXTENSIONS['image/jpeg'].add('.jpeg')
MIME_TO_EXTENSIONS['text/plain'].update({'.txt', '.text', '.log'})
MIME_TO_EXTENSIONS['application/json'].add('.jsonl')


class FileAnalyzer:
    """
    Analyzes files to extract metadata and detect characteristics.
    
    Provides robust file analysis with error handling for corrupted
    or unusual files. All analysis is read-only and safe.
    """

    def __init__(self):
        self._magic_mime = magic.Magic(mime=True)

    def analyze_file(self, filepath: Path) -> FileAnalysis:
        """
        Perform comprehensive analysis of a file.
        
        Args:
            filepath: Path to file to analyze
            
        Returns:
            FileAnalysis with detected metadata
            
        Raises:
            FileAnalysisError: If file cannot be analyzed
        """
        try:
            if not filepath.exists():
                raise FileAnalysisError(f"File not found: {filepath}")

            if not filepath.is_file():
                raise FileAnalysisError(f"Path is not a regular file: {filepath}")

            # Basic file properties
            stat = filepath.stat()
            filename = filepath.name
            file_extension = filepath.suffix.lower()
            file_size = stat.st_size

            # MIME type detection with fallback
            mime_type = self._detect_mime_type(filepath)
            
            # Normalize to our file type system
            file_type = MIME_TO_TYPE.get(mime_type, 'unknown')

            # Calculate checksum
            checksum = self._calculate_checksum(filepath)

            logger.debug(f"Analyzed {filename}: {mime_type} -> {file_type}")

            return FileAnalysis(
                filename=filename,
                file_extension=file_extension,
                mime_type=mime_type,
                file_type=file_type,
                file_size=file_size,
                checksum=checksum,
                analysis_timestamp=datetime.now()
            )

        except Exception as e:
            logger.error(f"Failed to analyze file {filepath}: {e}")
            raise FileAnalysisError(f"File analysis failed: {e}") from e

    def _detect_mime_type(self, filepath: Path) -> str:
        """
        Detect MIME type with fallbacks for edge cases.
        
        Uses python-magic for content-based detection with
        fallbacks for empty files and other edge cases.
        """
        try:
            # Handle empty files
            if filepath.stat().st_size == 0:
                return 'application/octet-stream'

            # Primary detection using libmagic
            mime_type = self._magic_mime.from_file(str(filepath))
            
            # Clean up common magic variations
            if mime_type:
                # Handle charset specifications
                mime_type = mime_type.split(';')[0].strip()
                
                # Map common variations to standard types
                mime_variations = {
                    'text/x-empty': 'application/octet-stream',
                    'application/CDFV2-corrupt': 'application/octet-stream',
                }
                mime_type = mime_variations.get(mime_type, mime_type)

            return mime_type or 'application/octet-stream'

        except Exception as e:
            logger.warning(f"MIME detection failed for {filepath}, using fallback: {e}")
            
            # Fallback to extension-based detection
            extension_mapping = {
                '.pdf': 'application/pdf',
                '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                '.txt': 'text/plain',
                '.json': 'application/json',
                '.html': 'text/html',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
            }
            
            return extension_mapping.get(filepath.suffix.lower(), 'application/octet-stream')

    def _calculate_checksum(self, filepath: Path) -> str:
        """Calculate MD5 checksum for file integrity checking."""
        try:
            hash_md5 = hashlib.md5()
            with open(filepath, 'rb') as f:
                # Read in chunks for memory efficiency
                for chunk in iter(lambda: f.read(4096), b''):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            logger.error(f"Checksum calculation failed for {filepath}: {e}")
            raise FileAnalysisError(f"Checksum calculation failed: {e}") from e

    def validate_file_integrity(self, filepath: Path, expected_checksum: str) -> bool:
        """
        Validate file hasn't been modified by comparing checksums.
        
        Args:
            filepath: Path to file to validate
            expected_checksum: Expected MD5 checksum
            
        Returns:
            True if checksums match, False otherwise
        """
        try:
            current_checksum = self._calculate_checksum(filepath)
            return current_checksum == expected_checksum
        except FileAnalysisError:
            return False


class FileManager:
    """
    Manages file operations including copying to managed storage.
    
    Handles organizing files by type, generating unique names for
    duplicates, and maintaining the managed directory structure.
    """

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.analyzer = FileAnalyzer()

    def copy_to_managed_storage(
        self, 
        source_path: Path, 
        preserve_metadata: bool = True
    ) -> ManagedFileResult:
        """
        Copy a file to managed storage with organization and deduplication.
        
        Args:
            source_path: Original file location
            preserve_metadata: Whether to preserve file timestamps
            
        Returns:
            ManagedFileResult with copy details
            
        Raises:
            FileOperationError: If copy operation fails
        """
        try:
            source_path = Path(source_path)
            
            if not source_path.exists():
                raise FileOperationError(f"Source file not found: {source_path}")

            # Analyze file first
            analysis = self.analyzer.analyze_file(source_path)
            
            # Determine managed storage location
            managed_path, was_renamed, original_name = self._get_managed_path(analysis)
            
            # Ensure target directory exists
            managed_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file
            if preserve_metadata:
                shutil.copy2(source_path, managed_path)
            else:
                shutil.copy(source_path, managed_path)
                
            logger.info(f"Copied {source_path} -> {managed_path}")

            return ManagedFileResult(
                source_path=source_path,
                managed_path=managed_path,
                file_analysis=analysis,
                was_renamed=was_renamed,
                original_name=original_name
            )

        except Exception as e:
            logger.error(f"Failed to copy {source_path} to managed storage: {e}")
            raise FileOperationError(f"Copy operation failed: {e}") from e

    def _get_managed_path(self, analysis: FileAnalysis) -> Tuple[Path, bool, Optional[str]]:
        """
        Determine managed storage path with deduplication.
        
        Returns:
            Tuple of (managed_path, was_renamed, original_name)
        """
        # Organize by detected file type
        type_dir = self.base_dir / analysis.file_type
        
        # Start with original filename
        base_name = Path(analysis.filename).stem
        extension = analysis.file_extension or f".{analysis.file_type}"
        
        # Handle duplicate names
        managed_path = type_dir / f"{base_name}{extension}"
        was_renamed = False
        original_name = None
        
        if managed_path.exists():
            # Generate unique name
            counter = 2
            original_name = analysis.filename
            while managed_path.exists():
                managed_path = type_dir / f"{base_name}_{counter}{extension}"
                counter += 1
            was_renamed = True
            
        return managed_path, was_renamed, original_name

    def get_managed_directories(self) -> Dict[str, Path]:
        """Get all managed storage directories grouped by file type."""
        directories = {}
        
        if not self.base_dir.exists():
            return directories
            
        for item in self.base_dir.iterdir():
            if item.is_dir():
                directories[item.name] = item
                
        return directories

    def cleanup_empty_directories(self) -> int:
        """Remove empty directories from managed storage."""
        removed_count = 0
        
        try:
            for type_dir in self.base_dir.iterdir():
                if type_dir.is_dir() and not any(type_dir.iterdir()):
                    type_dir.rmdir()
                    removed_count += 1
                    logger.info(f"Removed empty directory: {type_dir}")
        except Exception as e:
            logger.error(f"Directory cleanup failed: {e}")
            
        return removed_count


class FileAnalysisError(Exception):
    """File analysis operation errors."""
    pass


class FileOperationError(Exception):
    """File system operation errors."""
    pass


def get_default_storage_path() -> Path:
    """Get default managed storage path based on environment."""
    import os
    
    if storage_path := os.getenv('DOCS_FILES_DIR'):
        return Path(storage_path)
        
    return Path.cwd() / 'test_documents'