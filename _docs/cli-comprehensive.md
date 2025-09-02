# CLI Commands - Comprehensive Reference

This document provides complete details about what each CLI command does, where it creates files, and how it behaves. Use this as your primary reference for understanding the system's behavior.

## System Initialization

### `docs init`
**Purpose:** Sets up a new document management system in the current directory.

**What it creates:**
- **Database:** `./documents.db` (SQLite database with full schema)
- **Storage Directory:** `./test_documents/` (managed file storage)

**Database Schema Created:**
- `documents` table (id, filename, filepath, file_extension, mime_type, file_type, file_size, checksum, notes, requires_ocr, has_visual_elements, content_complexity, created_at)  
- `labels` table (id, name, created_at)
- `document_labels` junction table (document_id, label_id)
- All necessary indexes and constraints

**Behavior:**
- **Idempotent:** Safe to run multiple times (skips if database exists)
- Creates parent directories if needed
- Validates database connectivity after creation
- Shows system health check result

**Options:**
- `--force` / `-f`: **DESTRUCTIVE** - Recreates existing database (destroys all data)
  - Prompts for confirmation before destroying existing data
  - Use only when you want to start completely fresh

**Examples:**
```bash
docs init                    # Creates ./documents.db and ./test_documents/
docs init --force            # Recreates database (destroys existing data)
```

**Environment Variables:**
- `DOCS_DB_PATH`: Override database location (default: `./documents.db`)  
- `DOCS_FILES_DIR`: Override storage directory (default: `./test_documents`)

---

## Document Management

### `docs add <source_path>`
**Purpose:** Add a document to the managed collection with metadata tracking.

**What it does:**
1. **File Analysis:** Detects MIME type, calculates MD5 checksum, extracts file info
2. **File Copy:** Copies source file to managed storage with deduplication
3. **Metadata Entry:** Interactive REPL prompts for user metadata
4. **Database Record:** Creates document record with all metadata

**File Storage Organization:**
- Files organized by detected type: `test_documents/{type}/filename`
- **Deduplication:** If filename exists, appends `_2`, `_3`, etc.
- **Types detected:** pdf, docx, txt, xlsx, pptx, jpg, png, etc. (see MIME_TO_TYPE mapping)

**Interactive Prompts:**
- Labels (comma-separated list)
- Notes (free text)
- Requires OCR? (yes/no/unknown)
- Has visual elements? (yes/no/unknown)  
- Content complexity? (simple/structured/mixed/unknown)

**Options:**
- `--batch`: Skip interactive prompts, use default values (all unknowns, no labels/notes)

**Behavior:**
- **Not idempotent:** Each run creates a new document record (even for same file)
- Original source file is never modified or moved
- Failed operations clean up partial copies automatically
- Detects extension/MIME mismatches and warns user

**Examples:**
```bash
docs add /Downloads/contract.pdf
# → Copies to test_documents/pdf/contract.pdf
# → Opens interactive metadata prompts
# → Creates database record with ID (e.g., 42)

docs add ~/report.docx --batch  
# → Copies to test_documents/docx/report.docx
# → Uses default metadata (no prompts)
```

### `docs list`
**Purpose:** Display all documents in the collection with summary information.

**Display Format:**
- ID, filename, file type, file size, labels, creation date
- Sorted by creation date (newest first)
- Pagination support for large collections

**Options:**
- `--limit N` / `-l N`: Show only first N documents
- `--offset N`: Skip first N documents (for pagination)

**Behavior:**
- **Idempotent:** Read-only operation
- Shows helpful message if no documents exist
- Provides navigation hints for pagination

**Examples:**
```bash
docs list                        # Show all documents
docs list --limit 10             # Show first 10 documents
docs list --limit 10 --offset 10 # Show documents 11-20
```

### `docs show <document_id>`
**Purpose:** Display complete information for a specific document.

**Information Displayed:**
- **File Properties:** filename, file path, type, extension, MIME type, size, checksum
- **User Metadata:** labels, notes, OCR requirements, visual elements, complexity
- **System Info:** creation date, managed file location
- **Integrity Status:** Extension/MIME mismatch warnings

**Behavior:**
- **Idempotent:** Read-only operation
- Exits with error if document ID not found

**Examples:**
```bash
docs show 42                     # Show full details for document ID 42
```

### `docs edit <document_id>`
**Purpose:** Modify metadata for an existing document through interactive editor.

**What it modifies:**
- Labels (add/remove from current list)
- Notes (replace existing text)
- OCR requirements (yes/no/unknown)
- Visual elements flag (yes/no/unknown)
- Content complexity (simple/structured/mixed/unknown)

**What it CANNOT modify:**
- File content or location
- Auto-detected properties (filename, MIME type, checksum, etc.)
- Document ID or creation date

**Interactive Workflow:**
1. Shows current values for all fields
2. Prompts for updates to each field
3. Allows skipping fields (keeps current value)
4. Shows summary of changes before applying
5. Requires confirmation for changes

**Behavior:**
- **Not idempotent:** Changes are permanent
- No changes made if user cancels during workflow
- Displays updated document info after successful edit

**Examples:**
```bash
docs edit 42                     # Open interactive editor for document 42
```

---

## Quick Metadata Operations

### `docs label <document_id> <add|remove> <label_name>`
**Purpose:** Add or remove a single label without full edit workflow.

**Actions:**
- `add`: Adds label to document (fails if label already exists)
- `remove`: Removes label from document (fails if label doesn't exist)

**Behavior:**
- **Not idempotent:** Fails if trying to add existing label or remove non-existing label
- Shows current labels after successful operation
- Creates label in system if it doesn't exist (for `add` action)

**Examples:**
```bash
docs label 42 add contract       # Add "contract" label to document 42
docs label 42 remove outdated    # Remove "outdated" label from document 42
```

### `docs note <document_id> <note_text>`
**Purpose:** Set the notes field for a document directly.

**Behavior:**
- **Idempotent:** Overwrites existing notes completely
- Quote note text if it contains spaces or special characters

**Examples:**
```bash
docs note 42 "Updated contract template from legal team"
docs note 42 "No longer relevant"
```

---

## Document Removal

### `docs delete <document_id>`
**Purpose:** Remove a document from the collection.

**Default Behavior:**
- Removes database record
- Deletes managed file from storage
- Requires interactive confirmation before deletion

**Options:**
- `--keep-file`: Only removes database record, preserves managed file

**Confirmation Process:**
1. Shows document details (filename, path, labels)
2. Confirms deletion scope (record only vs. record + file)
3. Requires explicit user confirmation
4. Shows final result

**Behavior:**
- **Not idempotent:** Document gone after deletion
- Fails if document ID doesn't exist
- Cannot be undone (no trash/recycle bin)

**Examples:**
```bash
docs delete 42                   # Remove record and managed file
docs delete 42 --keep-file       # Remove record only, keep file
```

---

## System Operations

### `docs stats`
**Purpose:** Display database and system statistics.

**Information Displayed:**
- **Database:** Location, size in bytes, health status
- **Document Counts:** Total documents, labels
- **Storage:** Directory location, total size, files by type
- **Health Check:** Connectivity and integrity status

**File Type Breakdown:**
- Lists each detected file type (pdf, docx, txt, etc.)
- Shows count of files in each type directory
- Only includes directories that actually exist

**Behavior:**
- **Idempotent:** Read-only operation
- Shows storage directory status even if empty
- Reports database health issues

**Examples:**
```bash
docs stats                       # Show complete system statistics
```

### `docs validate`
**Purpose:** Check integrity of document files against database records.

**Validation Checks:**
1. **Missing Files:** Database records where managed file doesn't exist
2. **Checksum Mismatches:** Files that have been modified since import
3. **Extension Mismatches:** Files where extension doesn't match detected MIME type  
4. **Orphaned Files:** Files in managed storage not tracked in database

**Report Format:**
- Summary counts for each issue type
- Detailed listings in verbose mode (`--verbose`)
- Overall status (✅ All files valid or ❌ Issues found)

**Behavior:**
- **Idempotent:** Read-only operation, makes no changes
- Use `--verbose` to see detailed file-by-file issues
- Helpful for detecting manual file system changes

**Examples:**
```bash
docs validate                    # Quick integrity check
docs validate --verbose          # Detailed issue report
```

### `docs labels`
**Purpose:** List all labels that have been applied to documents.

**Display:**
- Alphabetically sorted list of unique labels
- Shows count of total labels
- Helpful for discovering available labels for filtering

**Behavior:**
- **Idempotent:** Read-only operation
- Shows empty message if no labels exist

**Examples:**
```bash
docs labels                      # List all labels in system
```

---

## Global Options

All commands support these global options:

### `--db-path PATH`
Override default database location.
- **Default:** `./documents.db`
- **Environment:** `DOCS_DB_PATH`

### `--storage-path PATH` 
Override default document storage directory.
- **Default:** `./test_documents`
- **Environment:** `DOCS_FILES_DIR`

### `--verbose` / `-v`
Enable verbose logging and detailed error messages.
- Shows SQLAlchemy query logging
- Includes full stack traces on errors
- More detailed validation reports

---

## File System Layout

After running `docs init`, your directory structure looks like:

```
project_directory/
├── documents.db                 # SQLite database
├── test_documents/              # Managed file storage
│   ├── pdf/                    # PDF files
│   ├── docx/                   # Word documents  
│   ├── txt/                    # Text files
│   ├── xlsx/                   # Excel files
│   ├── jpg/                    # JPEG images
│   └── unknown/                # Unrecognized types
└── (your other project files)
```

**Key Points:**
- Database and storage directory created in current working directory
- File type subdirectories created as needed (not pre-created)
- Original source files are never modified
- Empty type directories are automatically cleaned up

---

## Error Handling

### Common Error Scenarios:

**Database not initialized:**
- **Error:** "Database not found. Run 'docs init' to initialize."
- **Solution:** Run `docs init` first

**File doesn't exist:**
- **Error:** "Error: /path/file.pdf is not a regular file"  
- **Solution:** Check file path and permissions

**Document not found:**
- **Error:** "Document 999 not found"
- **Solution:** Use `docs list` to see available document IDs

**Permission errors:**
- **Error:** Various file system permission errors
- **Solution:** Check write permissions on current directory

### Recovery Actions:

**Corrupted database:**
```bash
docs init --force               # Recreates database (loses all data)
```

**Inconsistent file system:**
```bash
docs validate                   # Identify issues
# Manual cleanup of orphaned files as needed
```

**Missing managed files:**
- Files in database but missing from storage
- Use `docs validate` to identify
- Consider re-adding source files if available

---

## Integration Patterns

### Scripting with the CLI:
```bash
# Check if system is initialized
docs stats &>/dev/null || docs init

# Batch add files
for file in /source/*.pdf; do
    docs add "$file" --batch
done

# Get document count
doc_count=$(docs stats | grep "Documents:" | cut -d: -f2 | xargs)
```

### Pipeline Integration:
```bash
# Future Phase 3 functionality:
docs find "type:pdf AND label:sample" --export paths > eval_files.txt
cat eval_files.txt | xargs -I {} process_document {}
```

This comprehensive reference covers all currently implemented CLI functionality. Phase 3 will add the `docs find` command with boolean query support and export formats.