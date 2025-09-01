"""
Database schema, connection management, and core data models.

This module provides the foundation for all data operations in the system.
It handles database initialization, schema management, and provides
thread-safe connection handling.
"""

import sqlite3
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import (
    create_engine, 
    Column, 
    Integer, 
    Text, 
    DateTime, 
    CheckConstraint,
    ForeignKey,
    UniqueConstraint,
    Index
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from sqlalchemy.sql import func, text

logger = logging.getLogger(__name__)

Base = declarative_base()


class Document(Base):
    """
    Core document model representing a managed file in the system.
    
    Auto-detected fields are set during file analysis and should not
    be modified manually. Manual fields are controlled by the user
    through CLI interactions.
    """
    __tablename__ = 'documents'

    # Primary key
    id = Column(Integer, primary_key=True)

    # File system properties (auto-detected)
    filename = Column(Text, nullable=False)
    filepath = Column(Text, unique=True, nullable=False)  # Managed path
    original_path = Column(Text)  # Source path before import
    file_extension = Column(Text)  # .pdf, .docx, etc.
    mime_type = Column(Text)  # application/pdf, text/plain, etc.
    file_type = Column(Text)  # Normalized: pdf, docx, txt
    file_size = Column(Integer)  # Bytes
    checksum = Column(Text)  # MD5 hash for integrity

    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Manual metadata fields (user controlled)
    notes = Column(Text)
    requires_ocr = Column(
        Text,
        CheckConstraint("requires_ocr IN ('yes', 'no', 'unknown')"),
        default='unknown'
    )
    has_visual_elements = Column(
        Text,
        CheckConstraint("has_visual_elements IN ('yes', 'no', 'unknown')"),
        default='unknown'
    )
    content_complexity = Column(
        Text,
        CheckConstraint("content_complexity IN ('simple', 'structured', 'mixed', 'unknown')"),
        default='unknown'
    )

    # Relationships
    labels = relationship("DocumentLabel", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document(id={self.id}, filename='{self.filename}', type='{self.file_type}')>"


class Label(Base):
    """
    User-defined labels for organizing and categorizing documents.
    
    Labels provide a flexible tagging system for grouping documents
    by purpose, source, project, or any other criteria.
    """
    __tablename__ = 'labels'

    id = Column(Integer, primary_key=True)
    name = Column(Text, unique=True, nullable=False)
    description = Column(Text)

    # Relationships
    documents = relationship("DocumentLabel", back_populates="label", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Label(id={self.id}, name='{self.name}')>"


class DocumentLabel(Base):
    """
    Many-to-many relationship between documents and labels.
    
    This junction table allows documents to have multiple labels
    and labels to be applied to multiple documents.
    """
    __tablename__ = 'document_labels'

    document_id = Column(Integer, ForeignKey('documents.id'), primary_key=True)
    label_id = Column(Integer, ForeignKey('labels.id'), primary_key=True)

    # Relationships
    document = relationship("Document", back_populates="labels")
    label = relationship("Label", back_populates="documents")

    def __repr__(self):
        return f"<DocumentLabel(document_id={self.document_id}, label_id={self.label_id})>"


# Database performance indexes
Index('idx_documents_file_type', Document.file_type)
Index('idx_documents_requires_ocr', Document.requires_ocr)
Index('idx_documents_has_visual_elements', Document.has_visual_elements)
Index('idx_documents_content_complexity', Document.content_complexity)
Index('idx_documents_mime_type', Document.mime_type)
Index('idx_documents_created_at', Document.created_at)


@dataclass
class DatabaseConfig:
    """Configuration for database connection and behavior."""
    db_path: Path
    echo: bool = False  # SQLAlchemy query logging
    pool_pre_ping: bool = True  # Connection health checks
    connect_args: Dict[str, Any] = None

    def __post_init__(self):
        if self.connect_args is None:
            self.connect_args = {
                'timeout': 20,  # Connection timeout
                'check_same_thread': False,  # Allow multi-threading
            }


class DatabaseManager:
    """
    Thread-safe database connection and session management.
    
    Provides high-level database operations including initialization,
    health checks, and transaction management. Designed to handle
    both development and production environments gracefully.
    """

    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.engine = None
        self.SessionLocal = None
        self._initialized = False

    def initialize(self, force: bool = False) -> None:
        """
        Initialize database connection and create schema if needed.
        
        Args:
            force: If True, recreate the database even if it exists
            
        Raises:
            DatabaseError: If initialization fails
        """
        try:
            # Ensure parent directory exists
            self.config.db_path.parent.mkdir(parents=True, exist_ok=True)

            # Create SQLAlchemy engine
            db_url = f"sqlite:///{self.config.db_path}"
            self.engine = create_engine(
                db_url,
                echo=self.config.echo,
                pool_pre_ping=self.config.pool_pre_ping,
                connect_args=self.config.connect_args
            )

            # Create session factory
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )

            # Create tables if needed
            if force:
                logger.info(f"Force recreating database schema at {self.config.db_path}")
                Base.metadata.drop_all(bind=self.engine)
                Base.metadata.create_all(bind=self.engine)
            elif not self._schema_exists():
                logger.info(f"Creating database schema at {self.config.db_path}")
                Base.metadata.create_all(bind=self.engine)
            else:
                logger.info(f"Using existing database at {self.config.db_path}")

            self._initialized = True
            logger.info("Database initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise DatabaseError(f"Database initialization failed: {e}") from e

    def _schema_exists(self) -> bool:
        """Check if database schema exists."""
        try:
            with self.get_session() as session:
                # Try to query documents table
                session.execute(text("SELECT 1 FROM documents LIMIT 1"))
                return True
        except Exception:
            return False

    @contextmanager
    def get_session(self):
        """
        Get a database session with automatic cleanup.
        
        Provides transaction management with automatic rollback
        on errors and proper session cleanup.
        
        Yields:
            Session: SQLAlchemy database session
            
        Raises:
            DatabaseError: If session creation fails
        """
        if not self._initialized:
            raise DatabaseError("Database not initialized. Call initialize() first.")

        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()

    def health_check(self) -> Dict[str, Any]:
        """
        Perform database health check and return status information.
        
        Returns:
            Dict containing database status and statistics
        """
        try:
            with self.get_session() as session:
                # Basic connectivity test
                session.execute(text("SELECT 1"))
                
                # Get database statistics
                doc_count = session.query(Document).count()
                label_count = session.query(Label).count()
                
                # Check file existence
                db_exists = self.config.db_path.exists()
                db_size = self.config.db_path.stat().st_size if db_exists else 0

                return {
                    'status': 'healthy',
                    'database_path': str(self.config.db_path),
                    'database_exists': db_exists,
                    'database_size_bytes': db_size,
                    'document_count': doc_count,
                    'label_count': label_count,
                    'initialized': self._initialized
                }
        except Exception as e:
            return {
                'status': 'unhealthy',
                'error': str(e),
                'database_path': str(self.config.db_path),
                'initialized': self._initialized
            }

    def close(self) -> None:
        """Clean up database connections."""
        if self.engine:
            self.engine.dispose()
        self._initialized = False
        logger.info("Database connections closed")


class DatabaseError(Exception):
    """Database operation errors."""
    pass


def get_default_db_path() -> Path:
    """Get default database path based on environment and current directory."""
    import os
    
    # Check environment variable first
    if db_path := os.getenv('DOCS_DB_PATH'):
        return Path(db_path)
    
    # Default to current directory
    return Path.cwd() / 'documents.db'


def create_database_manager(db_path: Optional[Path] = None, **kwargs) -> DatabaseManager:
    """
    Create a configured database manager instance.
    
    Args:
        db_path: Path to database file (uses default if None)
        **kwargs: Additional DatabaseConfig parameters
        
    Returns:
        Configured DatabaseManager instance
    """
    if db_path is None:
        db_path = get_default_db_path()
    
    config = DatabaseConfig(db_path=db_path, **kwargs)
    return DatabaseManager(config)