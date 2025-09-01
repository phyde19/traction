# Document Organization System Architecture

## Purpose
A CLI-based system for manually organizing and querying test documents for RAG/search evaluation pipelines. Emphasizes human control and transparency over automation.

## Core Problem Solved
When developing document parsing or RAG systems, you accumulate test files but lose track of:
- What each file contains without opening it
- Which documents are good for specific test scenarios  
- How to systematically select document sets for evaluation

## Architecture Philosophy

### Manual Control First
- System only auto-detects file properties that can't be wrong (size, MIME type, checksum)
- All semantic metadata (OCR needs, complexity, purpose) controlled by user
- No automated content analysis or assumptions about document meaning

### Self-Contained Design  
- Documents copied to managed directory structure (`test_documents/`)
- SQLite database travels with documents
- No external dependencies or broken file links

### CLI-Optimized Workflow
- Interactive REPL for metadata entry during document addition
- Boolean query language for flexible document filtering
- Export formats designed for pipeline integration

## System Components

### Document Storage
```
test_documents/
├── pdf/            # Organized by file type
│   ├── contract.pdf
│   └── report.pdf
├── docx/
│   └── proposal.docx
└── txt/
    └── readme.txt
```

### Database Schema
```sql
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    filepath TEXT UNIQUE NOT NULL,        -- test_documents/pdf/file.pdf
    original_path TEXT,                   -- Source location before import
    file_extension TEXT,                  -- .pdf (from filename)
    mime_type TEXT,                      -- application/pdf (content-based)
    file_type TEXT,                      -- pdf (normalized from MIME)
    file_size INTEGER,
    checksum TEXT,                       -- MD5 for integrity checking
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Manual metadata fields (user controlled)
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

## Core Workflows

### Document Addition
```bash
docs add /path/to/contract.pdf
```
1. Copy file to `test_documents/pdf/contract.pdf` (with duplicate handling)
2. Auto-detect: filename, extension, MIME type, size, checksum
3. Create database record
4. Open interactive REPL for manual metadata:
   ```
   > Labels (comma-separated): legal, contract, sample
   > Notes: Corporate template from legal team
   > Requires OCR? [y/N]: n
   > Has visual elements? [y/N]: y
   > Content complexity [simple/structured/mixed]: structured
   ```

### Document Querying
```bash
docs find "type:pdf AND requires_ocr:no"
docs find "label:legal OR label:contract"
docs find "extension:.pdf AND NOT mime:application/pdf"  # Detect misnamed files
```

Query language supports:
- Field filters: `field:value`
- Boolean logic: `AND`, `OR`, `NOT`
- Grouping: `(expression1) OR (expression2)`
- Multiple values: `field:(value1 OR value2)`

### Pipeline Integration
```bash
# Export file paths for processing
docs find "label:sample AND type:pdf" --export paths > test_files.txt

# Export full metadata for analysis
docs find "requires_ocr:yes" --export json > ocr_candidates.json
```

## Auto-Detection Details

### What Gets Auto-Detected
```python
import magic
import hashlib
from pathlib import Path

def analyze_file(filepath):
    path = Path(filepath)
    return {
        'filename': path.name,
        'file_extension': path.suffix.lower(),
        'mime_type': magic.from_file(filepath, mime=True),
        'file_size': path.stat().st_size,
        'checksum': hashlib.md5(open(filepath, 'rb').read()).hexdigest()
    }
```

### MIME Type Benefits
- Detects misnamed files (`contract.pdf` that's actually Word doc)
- Reliable content-based type detection
- Enables integrity validation queries

### File Type Normalization  
```python
MIME_TO_TYPE = {
    'application/pdf': 'pdf',
    'text/plain': 'txt', 
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
    # ... more mappings
}
```

## Command Interface

### Core Commands
- `docs add <filepath>` - Add document with REPL metadata entry
- `docs list` - Display all documents in table format  
- `docs show <id>` - Show detailed document information
- `docs find <query>` - Query documents with boolean expressions
- `docs edit <id>` - Edit document metadata via REPL
- `docs label <id> add|remove <label>` - Quick label management

### Administrative Commands
- `docs init` - Initialize database and directory structure
- `docs validate` - Check file integrity against checksums
- `docs cleanup` - Remove database entries for missing files
- `docs stats` - Show database statistics including MIME mismatches

## Design Constraints

### What This System Does NOT Do
- Content analysis or automatic metadata extraction
- Full-text search or document indexing
- Document conversion or processing
- Multi-user access or permissions
- Web interfaces or complex UIs
- File versioning or history tracking

### Why These Constraints Matter
- Keeps system simple and predictable
- Eliminates incorrect automated assumptions
- Focuses on the core problem: organized document selection
- Enables fast iteration and reliable operation

## Integration Patterns

### Evaluation Pipeline Integration
```bash
# Select test documents
docs find "type:pdf AND label:sample" --export paths > eval_files.txt

# Run evaluation
python run_evaluation.py --input-files eval_files.txt

# Mark documents as evaluated
for id in $(docs find "type:pdf AND label:sample" --format ids); do
    docs label $id add evaluated_$(date +%Y%m%d)
done
```

### Quality Assurance
```bash
# Find potential file issues
docs find "extension:.pdf AND NOT mime:application/pdf"

# Validate all files
docs validate

# Check for unlabeled documents
docs find "NOT label:*"
```

This architecture provides a focused solution for systematic document organization with manual control, designed specifically for RAG/search evaluation workflows.