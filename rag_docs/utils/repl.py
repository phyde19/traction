"""
Interactive REPL utilities for metadata entry.

Provides user-friendly prompts and validation for entering
document metadata during the add workflow. Emphasizes 
transparency and easy correction of input.
"""

from typing import List, Optional, Dict, Any
import click


def prompt_for_document_metadata(filename: str, file_type: str) -> Dict[str, Any]:
    """
    Interactive REPL for entering document metadata.
    
    Provides a guided workflow for entering all manual metadata
    fields with helpful prompts and validation.
    
    Args:
        filename: Name of file being added (for context)
        file_type: Detected file type (for context)
        
    Returns:
        Dictionary with metadata values
    """
    click.echo(f"\n📄 Adding document: {click.style(filename, bold=True)} ({file_type})")
    click.echo("Please provide metadata for this document:\n")
    
    metadata = {}
    
    # Labels
    labels_input = click.prompt(
        "Labels (comma-separated, e.g., legal, contract, sample)",
        default="",
        show_default=False
    ).strip()
    
    if labels_input:
        # Parse and clean labels
        labels = [label.strip() for label in labels_input.split(',') if label.strip()]
        metadata['labels'] = labels
        if labels:
            click.echo(f"   → Labels: {', '.join(labels)}")
    else:
        metadata['labels'] = []
    
    # Notes  
    notes = click.prompt(
        "Notes (optional description)",
        default="",
        show_default=False
    ).strip()
    metadata['notes'] = notes if notes else None
    if notes:
        click.echo(f"   → Notes: {notes}")
    
    # OCR requirement
    ocr_help = "Does this document require OCR processing? (scanned/image-based content)"
    ocr_choice = click.prompt(
        f"{ocr_help}\n   Options: yes/no/unknown",
        type=click.Choice(['yes', 'no', 'unknown'], case_sensitive=False),
        default='unknown',
        show_default=True
    ).lower()
    metadata['requires_ocr'] = ocr_choice
    click.echo(f"   → Requires OCR: {ocr_choice}")
    
    # Visual elements
    visual_help = "Does this document have tables, charts, diagrams, or complex layouts?"
    visual_choice = click.prompt(
        f"{visual_help}\n   Options: yes/no/unknown",
        type=click.Choice(['yes', 'no', 'unknown'], case_sensitive=False),
        default='unknown',
        show_default=True
    ).lower()
    metadata['has_visual_elements'] = visual_choice  
    click.echo(f"   → Has visual elements: {visual_choice}")
    
    # Content complexity
    complexity_help = (
        "How complex is the text structure?\n"
        "   • simple: plain text, basic formatting\n" 
        "   • structured: tables, forms, clear sections\n"
        "   • mixed: combination of text, images, complex layouts"
    )
    complexity_choice = click.prompt(
        f"{complexity_help}\n   Options: simple/structured/mixed/unknown",
        type=click.Choice(['simple', 'structured', 'mixed', 'unknown'], case_sensitive=False),
        default='unknown',
        show_default=True
    ).lower()
    metadata['content_complexity'] = complexity_choice
    click.echo(f"   → Content complexity: {complexity_choice}")
    
    # Review and confirm
    click.echo(f"\n📋 Review metadata for {filename}:")
    click.echo(f"   Labels: {', '.join(metadata['labels']) if metadata['labels'] else '(none)'}")
    click.echo(f"   Notes: {metadata['notes'] or '(none)'}")
    click.echo(f"   Requires OCR: {metadata['requires_ocr']}")
    click.echo(f"   Has visual elements: {metadata['has_visual_elements']}")
    click.echo(f"   Content complexity: {metadata['content_complexity']}")
    
    if not click.confirm("\nProceed with this metadata?", default=True):
        click.echo("Metadata entry cancelled")
        return None
    
    return metadata


def prompt_for_metadata_update(current_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Interactive REPL for updating existing document metadata.
    
    Shows current values and allows selective updates.
    
    Args:
        current_metadata: Current metadata values
        
    Returns:
        Dictionary with updated metadata (only changed fields)
    """
    click.echo("\n✏️ Updating document metadata")
    click.echo("Press Enter to keep current values, or enter new values:\n")
    
    updates = {}
    
    # Labels
    current_labels = current_metadata.get('labels', [])
    current_labels_str = ', '.join(current_labels) if current_labels else '(none)'
    click.echo(f"Current labels: {current_labels_str}")
    
    labels_input = click.prompt(
        "New labels (comma-separated, or press Enter to keep current)",
        default="",
        show_default=False
    ).strip()
    
    if labels_input:
        new_labels = [label.strip() for label in labels_input.split(',') if label.strip()]
        updates['labels'] = new_labels
        click.echo(f"   → Updated labels: {', '.join(new_labels)}")
    
    # Notes
    current_notes = current_metadata.get('notes') or '(none)'
    click.echo(f"Current notes: {current_notes}")
    
    notes = click.prompt(
        "New notes (or press Enter to keep current)",
        default="",
        show_default=False
    ).strip()
    
    if notes:
        updates['notes'] = notes
        click.echo(f"   → Updated notes: {notes}")
    
    # OCR requirement
    current_ocr = current_metadata.get('requires_ocr', 'unknown')
    click.echo(f"Current OCR requirement: {current_ocr}")
    
    ocr_input = click.prompt(
        "Requires OCR? (yes/no/unknown, or press Enter to keep current)",
        default="",
        show_default=False
    ).strip().lower()
    
    if ocr_input and ocr_input in ['yes', 'no', 'unknown']:
        updates['requires_ocr'] = ocr_input
        click.echo(f"   → Updated OCR requirement: {ocr_input}")
    
    # Visual elements
    current_visual = current_metadata.get('has_visual_elements', 'unknown')
    click.echo(f"Current visual elements: {current_visual}")
    
    visual_input = click.prompt(
        "Has visual elements? (yes/no/unknown, or press Enter to keep current)",
        default="",
        show_default=False
    ).strip().lower()
    
    if visual_input and visual_input in ['yes', 'no', 'unknown']:
        updates['has_visual_elements'] = visual_input
        click.echo(f"   → Updated visual elements: {visual_input}")
    
    # Content complexity
    current_complexity = current_metadata.get('content_complexity', 'unknown')
    click.echo(f"Current complexity: {current_complexity}")
    
    complexity_input = click.prompt(
        "Content complexity? (simple/structured/mixed/unknown, or press Enter to keep current)",
        default="",
        show_default=False
    ).strip().lower()
    
    if complexity_input and complexity_input in ['simple', 'structured', 'mixed', 'unknown']:
        updates['content_complexity'] = complexity_input
        click.echo(f"   → Updated complexity: {complexity_input}")
    
    # Show what will be updated
    if updates:
        click.echo(f"\n📝 Changes to apply:")
        for key, value in updates.items():
            if key == 'labels':
                value_str = ', '.join(value) if value else '(none)'
            else:
                value_str = str(value)
            click.echo(f"   {key}: {value_str}")
        
        if not click.confirm("\nApply these changes?", default=True):
            click.echo("Update cancelled")
            return None
    else:
        click.echo("No changes specified")
        return None
    
    return updates


def display_document_info(doc_info, show_full: bool = False):
    """
    Display document information in a user-friendly format.
    
    Args:
        doc_info: DocumentInfo object
        show_full: Whether to show all details or summary
    """
    # Header with ID and filename
    click.echo(f"\n📄 Document #{doc_info.id}: {click.style(doc_info.filename, bold=True)}")
    
    if show_full:
        # Full details
        click.echo(f"   Type: {doc_info.file_type}")
        click.echo(f"   Size: {doc_info.file_size:,} bytes")
        click.echo(f"   Path: {doc_info.filepath}")
        
        if doc_info.original_path:
            click.echo(f"   Original: {doc_info.original_path}")
        
        click.echo(f"   Created: {doc_info.created_at[:19]}")  # Remove microseconds
        click.echo(f"   MIME: {doc_info.mime_type}")
        
        # Show extension mismatch warning
        if doc_info.has_extension_mismatch:
            click.echo(f"   ⚠ Extension mismatch: {doc_info.file_extension} vs {doc_info.mime_type}")
        
        # Metadata
        click.echo("   Metadata:")
        click.echo(f"     Labels: {', '.join(doc_info.labels) if doc_info.labels else '(none)'}")
        click.echo(f"     Notes: {doc_info.notes or '(none)'}")
        click.echo(f"     Requires OCR: {doc_info.requires_ocr}")
        click.echo(f"     Has visual elements: {doc_info.has_visual_elements}")
        click.echo(f"     Content complexity: {doc_info.content_complexity}")
    else:
        # Summary format
        labels_str = ', '.join(doc_info.labels[:3])  # First 3 labels
        if len(doc_info.labels) > 3:
            labels_str += f" (+{len(doc_info.labels) - 3} more)"
        
        click.echo(f"   {doc_info.file_type.upper()} | {doc_info.file_size:,} bytes | {labels_str or '(no labels)'}")


def confirm_deletion(doc_info, remove_file: bool = True) -> bool:
    """
    Confirm document deletion with clear warnings.
    
    Args:
        doc_info: DocumentInfo object  
        remove_file: Whether managed file will also be deleted
        
    Returns:
        True if user confirms deletion
    """
    click.echo(f"\n⚠️ Delete document #{doc_info.id}: {doc_info.filename}")
    
    if remove_file:
        click.echo(f"   This will remove the database record AND delete the managed file:")
        click.echo(f"   {doc_info.filepath}")
        click.echo(f"   This action cannot be undone.")
    else:
        click.echo(f"   This will remove the database record but keep the managed file:")
        click.echo(f"   {doc_info.filepath}")
    
    return click.confirm("Are you sure you want to delete this document?", default=False)