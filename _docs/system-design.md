# Document Organization System - Complete Design

## Purpose
A CLI-based system for organizing, labeling, and querying test documents for RAG/search evaluation pipelines. Emphasizes manual control and transparency over automation.

## Core Workflow

### Adding Documents
```bash
docs add /random/path/contract.pdf
```

**What happens:**
1. File copied to managed location: `test_documents/pdf/contract.pdf`
2. Record created in SQLite database
3. REPL prompts for manual metadata entry:
   ```
   > Adding: contract.pdf (PDF, 245KB)
   > 
   > Labels (comma-separated): legal, contract, sample
   > Notes: Corporate contract template from 2023
   > Requires OCR? [y/N]: n
   > Has tables/visual elements? [y/N]: y
   > Content complexity [simple/structured/mixed]: structured
   > 
   > Added document #47: contract.pdf
   ```

### Viewing & Managing
```bash
# List all documents
docs list
#47  contract.pdf          PDF  legal,contract,sample
#48  report_q4.docx        DOC  financial,report

# Show details
docs show 47

# Edit metadata
docs edit 47                    # Full REPL editor
docs label 47 add template     # Quick label changes
docs label 47 remove sample
docs note 47 "Updated description"
```

### Querying & Filtering
```bash
# Simple filters
docs find label:legal
docs find type:pdf
docs find ocr:no

# Boolean combinations
docs find "label:legal AND type:pdf"
docs find "label:contract OR label:agreement"
docs find "type:pdf AND NOT ocr:yes"

# Export for pipelines
docs find label:sample --export paths > test_files.txt
docs find "type:pdf AND ocr:no" --export json > metadata.json
```

## File Organization

### Managed Directory Structure
```
test_documents/
├── pdf/
│   ├── contract.pdf
│   ├── financial_report.pdf
│   └── scanned_invoice.pdf
├── docx/
│   ├── proposal.docx
│   └── meeting_notes.docx
├── txt/
│   ├── readme.txt
│   └── requirements.txt
└── other/
    ├── spreadsheet.xlsx
    └── presentation.pptx
```

### Benefits
- **Self-contained**: Database + files in one project
- **Portable**: Zip and move anywhere
- **No broken links**: Files never disappear
- **Organized**: Logical grouping by file type
- **Predictable**: Files are where you expect them

## Database Schema

### Core Tables
```sql
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    filepath TEXT UNIQUE NOT NULL,  -- Managed path: test_documents/pdf/file.pdf
    original_path TEXT,             -- Source path where file came from
    file_extension TEXT,            -- .pdf, .docx, .txt (from filename)
    mime_type TEXT,                 -- application/pdf, text/plain (from content)
    file_type TEXT,                 -- Normalized type: pdf, docx, txt (derived from mime_type)
    file_size INTEGER,
    checksum TEXT,                  -- MD5 hash for integrity checking
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Manual metadata fields
    notes TEXT,
    requires_ocr TEXT CHECK(requires_ocr IN ('yes', 'no', 'unknown')) DEFAULT 'unknown',
    has_visual_elements TEXT CHECK(has_visual_elements IN ('yes', 'no', 'unknown')) DEFAULT 'unknown',
    content_complexity TEXT CHECK(content_complexity IN ('simple', 'structured', 'mixed', 'unknown')) DEFAULT 'unknown'
);

CREATE TABLE labels (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE document_labels (
    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    label_id INTEGER REFERENCES labels(id) ON DELETE CASCADE,
    PRIMARY KEY (document_id, label_id)
);
```

## Metadata Philosophy

### Auto-Detected (System Controls)
- **filename**: Extracted from file path
- **filepath**: Managed location in test_documents/
- **file_extension**: Extension from filename (.pdf, .docx, .txt)
- **mime_type**: Actual content type detected from file content
- **file_size**: File system property in bytes
- **checksum**: MD5 hash for detecting file changes

### Manual Entry (User Controls)
- **labels**: Arbitrary tags (legal, contract, sample, financial)
- **notes**: Free-text description
- **requires_ocr**: Whether file needs OCR processing
- **has_visual_elements**: Tables, charts, complex layouts
- **content_complexity**: Text structure complexity

### Null-Friendly Design
All manual fields can be 'unknown' or empty. Partial information is fine - you can come back and fill in details later.

## Auto-Detection Details

### How File Analysis Works
```python
import magic
import hashlib
from pathlib import Path

def analyze_file(filepath):
    path = Path(filepath)
    
    # Basic file properties
    filename = path.name
    file_extension = path.suffix.lower()
    file_size = path.stat().st_size
    
    # Content-based MIME type detection
    mime_type = magic.from_file(filepath, mime=True)
    
    # File integrity hash
    with open(filepath, 'rb') as f:
        checksum = hashlib.md5(f.read()).hexdigest()
    
    return {
        'filename': filename,
        'file_extension': file_extension,
        'mime_type': mime_type,
        'file_size': file_size,
        'checksum': checksum
    }
```

### MIME Type Benefits
- **Catches misnamed files**: `contract.pdf` that's actually a Word doc
- **Reliable type detection**: Based on file content, not just extension
- **Future-proofing**: Can handle files without extensions
- **Validation**: Compare extension vs actual content type

### MIME Type to File Type Mapping
```python
MIME_TO_TYPE = {
    'application/pdf': 'pdf',
    'text/plain': 'txt',
    'text/markdown': 'md', 
    'text/html': 'html',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
    'application/msword': 'doc',
    'image/jpeg': 'jpg',
    'image/png': 'png',
    # Add more as needed
}

def normalize_file_type(mime_type: str) -> str:
    return MIME_TO_TYPE.get(mime_type, 'unknown')
```

### Example Mismatch Detection
```
filename: report.pdf
file_extension: .pdf  
mime_type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
file_type: docx (derived from MIME type)
→ WARNING: File extension suggests PDF but content is Word document
```

## Query Language

### Basic Syntax
```
field:value
field:(value1 OR value2)
field1:value1 AND field2:value2
NOT field:value
(field1:value1 OR field2:value2) AND field3:value3
```

### Supported Fields
- **type**: pdf, docx, txt, xlsx, etc.
- **label**: Any user-defined label
- **ocr**: yes, no, unknown
- **visual**: yes, no, unknown (has_visual_elements)
- **complexity**: simple, structured, mixed, unknown
- **size**: Ranges like ">1MB", "<100KB"

### Examples
```bash
docs find type:pdf                           # All PDFs
docs find "label:legal AND ocr:no"          # Legal docs that don't need OCR
docs find "type:(pdf OR docx) AND label:sample"  # Sample PDFs or Word docs
docs find "NOT label:processed"             # Unprocessed documents
```

## Export Formats

### File Paths
```bash
docs find label:sample --export paths
# Output:
# test_documents/pdf/contract.pdf
# test_documents/txt/readme.txt
```

### JSON Metadata
```bash
docs find label:sample --export json
# Output:
# [
#   {
#     "id": 47,
#     "filename": "contract.pdf", 
#     "filepath": "test_documents/pdf/contract.pdf",
#     "labels": ["legal", "contract", "sample"],
#     "requires_ocr": "no",
#     "content_complexity": "structured"
#   }
# ]
```

### CSV for Spreadsheets
```bash
docs find label:sample --export csv
# Output: CSV with all metadata columns
```

## Implementation Architecture

### CLI Structure
```
docs/
├── cli.py              # Main CLI entry point
├── commands/
│   ├── add.py         # Document addition with REPL
│   ├── list.py        # Listing and display
│   ├── find.py        # Query/filter commands
│   ├── edit.py        # Metadata editing
│   └── export.py      # Export functionality
├── services/
│   ├── document_service.py    # Core document operations
│   ├── query_service.py       # Query parsing and execution
│   └── file_manager.py        # File copying and organization
├── models/
│   ├── database.py    # SQLite setup and models
│   └── document.py    # Document data structures
└── utils/
    ├── repl.py        # Interactive metadata entry
    └── query_parser.py # Query string parsing
```

### Key Design Principles
- **Manual control**: User decides all metadata, system only handles file operations
- **Transparency**: Always show what's happening, easy to inspect state
- **Editability**: Quick commands to update any field
- **Self-contained**: Database and files travel together
- **CLI-first**: Optimized for command-line workflow

## File Handling Details

### Duplicate Names
If `contract.pdf` already exists, new file becomes `contract_2.pdf`, `contract_3.pdf`, etc.

### Integrity Checking
Checksums detect if managed files have been modified outside the system:
```bash
docs validate  # Check all files against stored checksums
```

### Cleanup
```bash
docs cleanup   # Remove database entries for missing files
```

This system provides complete control over document organization while keeping complexity low and workflow smooth.