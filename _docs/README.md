# Document Organization System

A CLI-based system for organizing, labeling, and querying test documents for RAG/search evaluation pipelines.

## What This Solves

When building document parsing or RAG systems, you need test files - but managing them becomes chaotic:
- Files scattered across different locations
- No systematic way to select "all PDFs that need OCR" or "small text files"
- Forgetting what's in each file
- Manually copying file paths into scripts

This system provides organized document management with manual control and transparency.

## Core Workflow

```bash
# Add documents (copies to managed location)
docs add /Downloads/contract.pdf
# → Interactive metadata entry
# → Stored in test_documents/pdf/contract.pdf

# Find and filter documents
docs find "type:pdf AND ocr:no"
docs find "label:sample OR label:legal"

# Export for pipelines
docs find label:sample --export paths > test_files.txt
```

## Key Features

- **Managed file storage**: Files copied to organized directory structure
- **Manual metadata control**: You decide all labels and properties
- **Flexible querying**: Boolean search with custom labels
- **Export integration**: Output file paths or JSON for pipelines
- **CLI-first design**: Optimized for command-line workflow

## Documentation

- **[Complete System Design](system-design.md)** - Full architecture and workflow details
- **[CLI Command Reference](cli-reference.md)** - All available commands and options

## Quick Example

```bash
# Initialize system
docs init

# Add a document
docs add /path/to/contract.pdf
> Labels: legal, contract, sample
> Requires OCR? [y/N]: n
> Has visual elements? [y/N]: y
> Added document #1

# Query documents
docs find type:pdf
docs find "label:legal AND ocr:no"

# Export for evaluation
docs find label:sample --export paths > eval_files.txt
```

The system emphasizes manual control - it only auto-detects file properties (extension, MIME type, size, checksum), while you control all meaningful metadata through simple CLI commands.