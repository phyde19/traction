"""
Document management commands for the CLI.

This module contains the core document operations: add, list, show, 
edit, and delete. Each command emphasizes manual control and provides
clear feedback to the user.
"""

import sys
from pathlib import Path
from typing import Optional

import click

from ..core.document import (
    DocumentCreateRequest, 
    DocumentUpdateRequest,
    DocumentServiceError, 
    DocumentNotFoundError
)
from ..utils.repl import (
    prompt_for_document_metadata,
    prompt_for_metadata_update, 
    display_document_info,
    confirm_deletion
)


def register_commands(cli_group):
    """Register all document management commands with the CLI group."""
    
    @cli_group.command()
    @click.argument('source_path', type=click.Path(exists=True, path_type=Path))
    @click.option('--batch', is_flag=True, help='Skip interactive metadata entry (use defaults)')
    @click.pass_context
    def add(ctx, source_path: Path, batch: bool):
        """
        Add a document to the managed collection.
        
        Copies the file to managed storage and prompts for metadata entry.
        The original file is left unchanged.
        
        SOURCE_PATH: Path to the document to add
        
        Examples:
            docs add /Downloads/contract.pdf
            docs add ~/Documents/report.docx --batch
        """
        _add_command(ctx, source_path, batch)
    
    @cli_group.command()
    @click.option('--limit', '-l', type=int, help='Maximum number of documents to show')
    @click.option('--offset', type=int, default=0, help='Number of documents to skip')
    @click.pass_context
    def list(ctx, limit: Optional[int], offset: int):
        """
        List all documents in the collection.
        
        Shows documents in reverse chronological order (newest first).
        Use --limit and --offset for pagination.
        
        Examples:
            docs list                    # Show all documents
            docs list --limit 10         # Show first 10 documents  
            docs list --limit 10 --offset 10  # Show documents 11-20
        """
        _list_command(ctx, limit, offset)
    
    @cli_group.command()
    @click.argument('document_id', type=int)
    @click.pass_context
    def show(ctx, document_id: int):
        """
        Show detailed information for a specific document.
        
        Displays all metadata, file information, and system details
        for the specified document ID.
        
        DOCUMENT_ID: The numeric ID of the document to show
        
        Examples:
            docs show 42
        """
        _show_command(ctx, document_id)
    
    @cli_group.command()
    @click.argument('document_id', type=int)
    @click.pass_context
    def edit(ctx, document_id: int):
        """
        Edit metadata for an existing document.
        
        Opens an interactive editor to modify labels, notes, and other
        metadata fields. File content and location are not changed.
        
        DOCUMENT_ID: The numeric ID of the document to edit
        
        Examples:
            docs edit 42
        """
        _edit_command(ctx, document_id)
    
    @cli_group.command()
    @click.argument('document_id', type=int)
    @click.argument('action', type=click.Choice(['add', 'remove']))
    @click.argument('label_name')
    @click.pass_context
    def label(ctx, document_id: int, action: str, label_name: str):
        """
        Add or remove a label from a document.
        
        Quick way to modify document labels without full edit workflow.
        
        DOCUMENT_ID: The numeric ID of the document
        ACTION: Either 'add' or 'remove'  
        LABEL_NAME: The label to add or remove
        
        Examples:
            docs label 42 add contract
            docs label 42 remove outdated
        """
        _label_command(ctx, document_id, action, label_name)
    
    @cli_group.command()
    @click.argument('document_id', type=int)
    @click.argument('note_text')
    @click.pass_context
    def note(ctx, document_id: int, note_text: str):
        """
        Set the notes field for a document.
        
        Quick way to update document notes without full edit workflow.
        
        DOCUMENT_ID: The numeric ID of the document
        NOTE_TEXT: The note text to set
        
        Examples:
            docs note 42 "Updated contract template from legal team"
        """
        _note_command(ctx, document_id, note_text)
    
    @cli_group.command()
    @click.argument('document_id', type=int)
    @click.option('--keep-file', is_flag=True, help='Keep the managed file (only remove database record)')
    @click.pass_context
    def delete(ctx, document_id: int, keep_file: bool):
        """
        Delete a document from the collection.
        
        By default, removes both the database record and the managed file.
        Use --keep-file to preserve the managed file.
        
        DOCUMENT_ID: The numeric ID of the document to delete
        
        Examples:
            docs delete 42              # Remove record and file
            docs delete 42 --keep-file  # Remove record only
        """
        _delete_command(ctx, document_id, keep_file)
    
    @cli_group.command()
    @click.pass_context
    def labels(ctx):
        """
        List all labels used in the system.
        
        Shows all labels that have been applied to documents,
        useful for discovering available labels for filtering.
        """
        _labels_command(ctx)


def _add_command(ctx, source_path: Path, batch: bool):
    """Implementation of the add command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        # Validate source file
        if not source_path.is_file():
            click.echo(f"Error: {source_path} is not a regular file", err=True)
            sys.exit(1)
        
        # Quick file analysis for context
        file_analysis = cli_ctx.file_manager.analyzer.analyze_file(source_path)
        
        # Get metadata via REPL or use defaults  
        if batch:
            click.echo(f"Adding {source_path.name} in batch mode...")
            metadata = {
                'labels': [],
                'notes': None,
                'requires_ocr': 'unknown',
                'has_visual_elements': 'unknown', 
                'content_complexity': 'unknown'
            }
        else:
            metadata = prompt_for_document_metadata(
                filename=file_analysis.filename,
                file_type=file_analysis.file_type
            )
            
            if metadata is None:
                click.echo("Document addition cancelled")
                return
        
        # Create document
        request = DocumentCreateRequest(
            source_path=source_path,
            labels=metadata.get('labels', []),
            notes=metadata.get('notes'),
            requires_ocr=metadata.get('requires_ocr', 'unknown'),
            has_visual_elements=metadata.get('has_visual_elements', 'unknown'),
            content_complexity=metadata.get('content_complexity', 'unknown')
        )
        
        click.echo("\n🔄 Processing...")
        doc_info = cli_ctx.document_service.create_document(request)
        
        # Success message
        click.echo(f"✅ Document added successfully!")
        click.echo(f"   ID: {doc_info.id}")
        click.echo(f"   Stored as: {doc_info.filepath}")
        
        # Show any important detections
        if doc_info.has_extension_mismatch:
            click.echo(f"   ⚠ Extension mismatch detected: {doc_info.file_extension} vs {doc_info.mime_type}")
            
    except DocumentServiceError as e:
        click.echo(f"Failed to add document: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _list_command(ctx, limit: Optional[int], offset: int):
    """Implementation of the list command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        documents = cli_ctx.document_service.list_documents(limit=limit, offset=offset)
        
        if not documents:
            if offset > 0:
                click.echo(f"No documents found at offset {offset}")
            else:
                click.echo("No documents found. Use 'docs add' to add some documents.")
            return
        
        # Header
        total_shown = len(documents)
        if limit:
            click.echo(f"📚 Showing {total_shown} documents (limit: {limit}, offset: {offset}):")
        else:
            click.echo(f"📚 All documents ({total_shown} total):")
        
        # List documents
        for doc in documents:
            display_document_info(doc, show_full=False)
        
        # Footer with navigation hints
        if limit and len(documents) == limit:
            click.echo(f"\n💡 Use --offset {offset + limit} to see more documents")
            
    except Exception as e:
        click.echo(f"Failed to list documents: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _show_command(ctx, document_id: int):
    """Implementation of the show command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        doc_info = cli_ctx.document_service.get_document(document_id)
        display_document_info(doc_info, show_full=True)
        
    except DocumentNotFoundError:
        click.echo(f"Document {document_id} not found", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Failed to show document: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _edit_command(ctx, document_id: int):
    """Implementation of the edit command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        # Get current document
        doc_info = cli_ctx.document_service.get_document(document_id)
        
        # Show current info
        click.echo(f"Editing document #{document_id}: {doc_info.filename}")
        
        # Get updates via REPL
        current_metadata = {
            'labels': doc_info.labels,
            'notes': doc_info.notes,
            'requires_ocr': doc_info.requires_ocr,
            'has_visual_elements': doc_info.has_visual_elements,
            'content_complexity': doc_info.content_complexity
        }
        
        updates = prompt_for_metadata_update(current_metadata)
        
        if updates is None:
            return
            
        if not updates:
            click.echo("No changes made")
            return
        
        # Apply updates
        update_request = DocumentUpdateRequest(**updates)
        updated_doc = cli_ctx.document_service.update_document(document_id, update_request)
        
        click.echo(f"✅ Document {document_id} updated successfully")
        
        # Show updated info
        display_document_info(updated_doc, show_full=True)
        
    except DocumentNotFoundError:
        click.echo(f"Document {document_id} not found", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Failed to edit document: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _label_command(ctx, document_id: int, action: str, label_name: str):
    """Implementation of the label command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        if action == 'add':
            updated_doc = cli_ctx.document_service.add_label(document_id, label_name)
            click.echo(f"✅ Added label '{label_name}' to document {document_id}")
        else:  # remove
            updated_doc = cli_ctx.document_service.remove_label(document_id, label_name)
            click.echo(f"✅ Removed label '{label_name}' from document {document_id}")
        
        # Show current labels
        if updated_doc.labels:
            click.echo(f"   Current labels: {', '.join(updated_doc.labels)}")
        else:
            click.echo(f"   No labels remaining")
            
    except DocumentNotFoundError:
        click.echo(f"Document {document_id} not found", err=True)
        sys.exit(1)
    except DocumentServiceError as e:
        click.echo(f"Label operation failed: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _note_command(ctx, document_id: int, note_text: str):
    """Implementation of the note command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        update_request = DocumentUpdateRequest(notes=note_text)
        updated_doc = cli_ctx.document_service.update_document(document_id, update_request)
        
        click.echo(f"✅ Updated notes for document {document_id}")
        click.echo(f"   Notes: {updated_doc.notes}")
        
    except DocumentNotFoundError:
        click.echo(f"Document {document_id} not found", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Failed to update notes: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _delete_command(ctx, document_id: int, keep_file: bool):
    """Implementation of the delete command."""
    cli_ctx = ctx.obj['cli_ctx']  
    cli_ctx.initialize_services()
    
    try:
        # Get document info for confirmation
        doc_info = cli_ctx.document_service.get_document(document_id)
        
        # Confirm deletion
        remove_file = not keep_file
        if not confirm_deletion(doc_info, remove_file):
            click.echo("Deletion cancelled")
            return
        
        # Delete document
        cli_ctx.document_service.delete_document(document_id, remove_file=remove_file)
        
        if remove_file:
            click.echo(f"✅ Document {document_id} and managed file deleted")
        else:
            click.echo(f"✅ Document {document_id} removed from database (file kept)")
            click.echo(f"   File location: {doc_info.filepath}")
            
    except DocumentNotFoundError:
        click.echo(f"Document {document_id} not found", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Failed to delete document: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def _labels_command(ctx):
    """Implementation of the labels command."""
    cli_ctx = ctx.obj['cli_ctx']
    cli_ctx.initialize_services()
    
    try:
        all_labels = cli_ctx.document_service.get_all_labels()
        
        if not all_labels:
            click.echo("No labels found")
            return
        
        click.echo(f"🏷️ All labels ({len(all_labels)} total):")
        for label in all_labels:
            click.echo(f"   {label}")
            
    except Exception as e:
        click.echo(f"Failed to list labels: {e}", err=True)
        if cli_ctx.verbose:
            import traceback
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)