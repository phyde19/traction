"""
Main CLI entry point for document organization system.

This module defines the main command group and handles global configuration,
error handling, and logging setup for all CLI commands.
"""

import logging
import sys
from pathlib import Path
from typing import Optional

import click

from ..core.database import create_database_manager, get_default_db_path, DatabaseError
from ..core.file_manager import FileManager, get_default_storage_path
from ..core.document import DocumentService

# Commands will be imported at the end to avoid circular imports

logger = logging.getLogger(__name__)


class CLIContext:
    """
    Shared context for CLI commands.
    
    Provides access to configured services and handles
    initialization and cleanup across command invocations.
    """
    
    def __init__(self):
        self.db_path: Optional[Path] = None
        self.storage_path: Optional[Path] = None
        self.db_manager = None
        self.file_manager = None
        self.document_service = None
        self.verbose = False
        
    def initialize_services(self) -> None:
        """Initialize database and file services."""
        try:
            # Set up database
            self.db_manager = create_database_manager(
                db_path=self.db_path,
                echo=self.verbose  # SQLAlchemy query logging in verbose mode
            )
            
            # Set up file manager
            self.file_manager = FileManager(self.storage_path)
            
            # Set up document service
            self.document_service = DocumentService(self.db_manager, self.file_manager)
            
            # Check if database exists and is initialized
            if not self.db_path.exists():
                click.echo(
                    f"Database not found at {self.db_path}. "
                    f"Run 'docs init' to initialize.", 
                    err=True
                )
                sys.exit(1)
                
        except DatabaseError as e:
            click.echo(f"Database error: {e}", err=True)
            sys.exit(1)
        except Exception as e:
            click.echo(f"Initialization error: {e}", err=True)
            if self.verbose:
                import traceback
                click.echo(traceback.format_exc(), err=True)
            sys.exit(1)


def setup_logging(verbose: bool) -> None:
    """Configure logging based on verbosity level."""
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s' if verbose else '%(levelname)s: %(message)s',
        handlers=[logging.StreamHandler()]
    )


@click.group()
@click.option(
    '--db-path',
    type=click.Path(path_type=Path),
    envvar='DOCS_DB_PATH',
    help='Path to database file (default: ./documents.db)'
)
@click.option(
    '--storage-path', 
    type=click.Path(path_type=Path),
    envvar='DOCS_FILES_DIR',
    help='Path to document storage directory (default: ./test_documents)'
)
@click.option(
    '--verbose', '-v',
    is_flag=True,
    help='Enable verbose logging'
)
@click.pass_context
def cli(ctx, db_path: Optional[Path], storage_path: Optional[Path], verbose: bool):
    """
    Document organization system for RAG/search evaluation pipelines.
    
    Organize, label, and query test documents with manual control
    and transparency. Files are copied to managed storage and
    tracked in a SQLite database.
    
    Environment Variables:
        DOCS_DB_PATH: Database file location
        DOCS_FILES_DIR: Document storage directory
    
    Examples:
        docs init                    # Initialize system
        docs add /path/to/file.pdf   # Add document with metadata
        docs find "type:pdf"         # Query documents
        docs list                    # Show all documents
    """
    # Set up logging
    setup_logging(verbose)
    
    # Create CLI context
    cli_ctx = CLIContext()
    cli_ctx.db_path = db_path or get_default_db_path()
    cli_ctx.storage_path = storage_path or get_default_storage_path()
    cli_ctx.verbose = verbose
    
    # Store in Click context for subcommands
    ctx.ensure_object(dict)
    ctx.obj['cli_ctx'] = cli_ctx


@cli.command()
@click.option(
    '--force', '-f',
    is_flag=True,
    help='Force initialization, recreating existing database'
)
@click.pass_context
def init(ctx, force: bool):
    """
    Initialize document database and storage directory.
    
    Creates the SQLite database with required schema and sets up
    the managed document storage directory structure.
    
    Use --force to recreate an existing database (WARNING: destroys all data).
    """
    cli_ctx = ctx.obj['cli_ctx']
    
    try:
        # Create storage directory
        cli_ctx.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        db_manager = create_database_manager(
            db_path=cli_ctx.db_path,
            echo=cli_ctx.verbose
        )
        
        if force:
            click.echo(f"Force recreating database at {cli_ctx.db_path}")
            if cli_ctx.db_path.exists():
                click.confirm(
                    "This will destroy all existing data. Continue?", 
                    abort=True
                )
        
        db_manager.initialize(force=force)
        
        click.echo(f"✓ Database initialized: {cli_ctx.db_path}")
        click.echo(f"✓ Storage directory ready: {cli_ctx.storage_path}")
        
        # Show health check
        health = db_manager.health_check()
        if health['status'] == 'healthy':
            click.echo("✓ System ready")
        else:
            click.echo(f"⚠ System status: {health.get('error', 'unknown issue')}", err=True)
            
    except Exception as e:
        click.echo(f"Initialization failed: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


@cli.command()
@click.pass_context  
def stats(ctx):
    """
    Show database and system statistics.
    
    Displays document counts, storage usage, and system health information.
    """
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        # Get database health info
        health = cli_ctx.db_manager.health_check()
        
        if health['status'] != 'healthy':
            click.echo(f"⚠ Database unhealthy: {health.get('error')}", err=True)
            return
        
        # Display statistics
        click.echo("📊 System Statistics")
        click.echo(f"Database: {health['database_path']}")
        click.echo(f"Database size: {health['database_size_bytes']:,} bytes")
        click.echo(f"Documents: {health['document_count']:,}")
        click.echo(f"Labels: {health['label_count']:,}")
        
        # Storage directory info
        if cli_ctx.storage_path.exists():
            storage_size = sum(f.stat().st_size for f in cli_ctx.storage_path.rglob('*') if f.is_file())
            click.echo(f"Storage: {cli_ctx.storage_path}")
            click.echo(f"Storage size: {storage_size:,} bytes")
            
            # Count files by type
            type_dirs = cli_ctx.file_manager.get_managed_directories()
            if type_dirs:
                click.echo("\nFiles by type:")
                for file_type, type_dir in sorted(type_dirs.items()):
                    if type_dir.exists():
                        file_count = len([f for f in type_dir.iterdir() if f.is_file()])
                        click.echo(f"  {file_type}: {file_count:,} files")
        else:
            click.echo(f"Storage directory not found: {cli_ctx.storage_path}")
            
    except Exception as e:
        click.echo(f"Stats failed: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def validate(ctx):
    """
    Validate document files against database records.
    
    Checks for missing files, checksum mismatches, and other
    integrity issues. Reports problems without making changes.
    """
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        click.echo("🔍 Validating document files...")
        
        report = cli_ctx.document_service.validate_document_files()
        
        # Summary
        click.echo(f"\n📋 Validation Report")
        click.echo(f"Total documents: {report['total_documents']}")
        
        # Issues
        issues_found = False
        
        if report['missing_files'] > 0:
            issues_found = True
            click.echo(f"❌ Missing files: {report['missing_files']}")
            if cli_ctx.verbose:
                for issue in report['issues']['missing_files']:
                    click.echo(f"   ID {issue['id']}: {issue['filepath']}")
        
        if report['checksum_mismatches'] > 0:
            issues_found = True  
            click.echo(f"❌ Checksum mismatches: {report['checksum_mismatches']}")
            if cli_ctx.verbose:
                for issue in report['issues']['checksum_mismatches']:
                    click.echo(f"   ID {issue['id']}: {issue['filepath']}")
        
        if report['extension_mismatches'] > 0:
            issues_found = True
            click.echo(f"⚠ Extension/MIME mismatches: {report['extension_mismatches']}")
            if cli_ctx.verbose:
                for issue in report['issues']['extension_mismatches']:
                    click.echo(f"   ID {issue['id']}: {issue['filename']} "
                             f"({issue['extension']} vs {issue['mime_type']})")
        
        if report['orphaned_files'] > 0:
            issues_found = True
            click.echo(f"⚠ Orphaned files: {report['orphaned_files']}")
            if cli_ctx.verbose:
                for filepath in report['issues']['orphaned_files']:
                    click.echo(f"   {filepath}")
        
        if not issues_found:
            click.echo("✅ All files valid")
        
    except Exception as e:
        click.echo(f"Validation failed: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def main():
    """Entry point for the CLI application."""
    # Register commands with the CLI group
    from .commands import register_commands
    register_commands(cli)
    
    try:
        cli()
    except KeyboardInterrupt:
        click.echo("\nOperation cancelled by user", err=True)
        sys.exit(130)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    main()