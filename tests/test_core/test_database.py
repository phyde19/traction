"""
Tests for database operations and schema management.
"""

import pytest
import tempfile
from pathlib import Path

from rag_docs.core.database import (
    DatabaseManager,
    DatabaseConfig,
    DatabaseError,
    Document,
    Label,
    DocumentLabel,
    create_database_manager
)


@pytest.fixture
def temp_db_path():
    """Provide a temporary database path."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = Path(f.name)
    
    # Remove the file so we can test creation
    db_path.unlink()
    
    yield db_path
    
    # Cleanup
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def db_manager(temp_db_path):
    """Provide an initialized database manager."""
    config = DatabaseConfig(db_path=temp_db_path)
    manager = DatabaseManager(config)
    manager.initialize()
    return manager


class TestDatabaseManager:
    """Test database manager functionality."""

    def test_initialization_creates_database(self, temp_db_path):
        """Test that initialization creates database file and schema."""
        config = DatabaseConfig(db_path=temp_db_path)
        manager = DatabaseManager(config)
        
        # Database file shouldn't exist yet
        assert not temp_db_path.exists()
        
        # Initialize
        manager.initialize()
        
        # Database file should exist
        assert temp_db_path.exists()
        
        # Should be able to query tables
        with manager.get_session() as session:
            from sqlalchemy.sql import text
            result = session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
            tables = [row[0] for row in result.fetchall()]
            
            assert 'documents' in tables
            assert 'labels' in tables
            assert 'document_labels' in tables

    def test_initialization_force_recreates_database(self, temp_db_path):
        """Test that force initialization recreates existing database."""
        config = DatabaseConfig(db_path=temp_db_path)
        manager = DatabaseManager(config)
        
        # Create initial database
        manager.initialize()
        
        # Add some data
        with manager.get_session() as session:
            doc = Document(
                filename='test.pdf',
                filepath='/test/test.pdf',
                file_type='pdf'
            )
            session.add(doc)
        
        # Force reinitialize
        manager.initialize(force=True)
        
        # Data should be gone
        with manager.get_session() as session:
            count = session.query(Document).count()
            assert count == 0

    def test_session_context_manager(self, db_manager):
        """Test session context manager handles transactions correctly."""
        # Successful transaction
        with db_manager.get_session() as session:
            doc = Document(
                filename='test.pdf',
                filepath='/test/test.pdf',
                file_type='pdf'
            )
            session.add(doc)
        
        # Document should be committed
        with db_manager.get_session() as session:
            count = session.query(Document).count()
            assert count == 1

        # Failed transaction should rollback
        try:
            with db_manager.get_session() as session:
                doc = Document(
                    filename='test2.pdf',
                    filepath='/test/test.pdf',  # Duplicate filepath should fail
                    file_type='pdf'
                )
                session.add(doc)
        except:
            pass  # Expected to fail
        
        # Should still only have one document
        with db_manager.get_session() as session:
            count = session.query(Document).count()
            assert count == 1

    def test_health_check_healthy_database(self, db_manager):
        """Test health check returns correct status for healthy database."""
        health = db_manager.health_check()
        
        assert health['status'] == 'healthy'
        assert health['database_exists'] is True
        assert health['document_count'] == 0
        assert health['label_count'] == 0
        assert health['initialized'] is True

    def test_health_check_with_data(self, db_manager):
        """Test health check counts data correctly."""
        # Add test data
        with db_manager.get_session() as session:
            doc = Document(
                filename='test.pdf',
                filepath='/test/test.pdf',
                file_type='pdf'
            )
            label = Label(name='test_label')
            session.add_all([doc, label])
        
        health = db_manager.health_check()
        
        assert health['status'] == 'healthy'
        assert health['document_count'] == 1
        assert health['label_count'] == 1

    def test_uninitialised_manager_raises_error(self, temp_db_path):
        """Test that using uninitialized manager raises error."""
        config = DatabaseConfig(db_path=temp_db_path)
        manager = DatabaseManager(config)
        
        with pytest.raises(DatabaseError, match="not initialized"):
            with manager.get_session():
                pass


class TestModels:
    """Test database models and relationships."""

    def test_document_model_creation(self, db_manager):
        """Test creating document records."""
        with db_manager.get_session() as session:
            doc = Document(
                filename='contract.pdf',
                filepath='/managed/pdf/contract.pdf',
                original_path='/source/contract.pdf',
                file_extension='.pdf',
                mime_type='application/pdf',
                file_type='pdf',
                file_size=12345,
                checksum='abc123',
                notes='Test document',
                requires_ocr='no',
                has_visual_elements='yes',
                content_complexity='structured'
            )
            session.add(doc)
        
        # Retrieve and verify
        with db_manager.get_session() as session:
            retrieved = session.query(Document).filter(Document.filename == 'contract.pdf').first()
            
            assert retrieved is not None
            assert retrieved.filepath == '/managed/pdf/contract.pdf'
            assert retrieved.file_type == 'pdf'
            assert retrieved.requires_ocr == 'no'
            assert retrieved.created_at is not None

    def test_label_model_creation(self, db_manager):
        """Test creating label records."""
        with db_manager.get_session() as session:
            label = Label(name='legal', description='Legal documents')
            session.add(label)
        
        # Retrieve and verify
        with db_manager.get_session() as session:
            retrieved = session.query(Label).filter(Label.name == 'legal').first()
            
            assert retrieved is not None
            assert retrieved.description == 'Legal documents'

    def test_document_label_relationship(self, db_manager):
        """Test many-to-many relationship between documents and labels."""
        with db_manager.get_session() as session:
            # Create document and labels
            doc = Document(filename='test.pdf', filepath='/test/test.pdf', file_type='pdf')
            label1 = Label(name='legal')
            label2 = Label(name='contract')
            
            session.add_all([doc, label1, label2])
            session.flush()  # Get IDs
            
            # Create relationships
            rel1 = DocumentLabel(document_id=doc.id, label_id=label1.id)
            rel2 = DocumentLabel(document_id=doc.id, label_id=label2.id)
            session.add_all([rel1, rel2])
        
        # Verify relationships
        with db_manager.get_session() as session:
            doc = session.query(Document).filter(Document.filename == 'test.pdf').first()
            label_names = [dl.label.name for dl in doc.labels]
            
            assert len(label_names) == 2
            assert 'legal' in label_names
            assert 'contract' in label_names

    def test_cascade_delete(self, db_manager):
        """Test that deleting document cascades to relationships."""
        with db_manager.get_session() as session:
            # Create document with label
            doc = Document(filename='test.pdf', filepath='/test/test.pdf', file_type='pdf')
            label = Label(name='test')
            session.add_all([doc, label])
            session.flush()
            
            rel = DocumentLabel(document_id=doc.id, label_id=label.id)
            session.add(rel)
            doc_id = doc.id
        
        # Verify relationship exists
        with db_manager.get_session() as session:
            rel_count = session.query(DocumentLabel).filter(DocumentLabel.document_id == doc_id).count()
            assert rel_count == 1
        
        # Delete document
        with db_manager.get_session() as session:
            doc = session.query(Document).filter(Document.id == doc_id).first()
            session.delete(doc)
        
        # Relationship should be deleted but label should remain
        with db_manager.get_session() as session:
            rel_count = session.query(DocumentLabel).filter(DocumentLabel.document_id == doc_id).count()
            label_count = session.query(Label).filter(Label.name == 'test').count()
            
            assert rel_count == 0
            assert label_count == 1


class TestDatabaseConfig:
    """Test database configuration handling."""

    def test_config_defaults(self, temp_db_path):
        """Test configuration defaults."""
        config = DatabaseConfig(db_path=temp_db_path)
        
        assert config.echo is False
        assert config.pool_pre_ping is True
        assert 'timeout' in config.connect_args
        assert config.connect_args['check_same_thread'] is False

    def test_create_database_manager_factory(self, temp_db_path):
        """Test factory function for creating database manager."""
        manager = create_database_manager(db_path=temp_db_path, echo=True)
        
        assert isinstance(manager, DatabaseManager)
        assert manager.config.db_path == temp_db_path
        assert manager.config.echo is True