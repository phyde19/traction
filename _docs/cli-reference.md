# CLI Command Reference

## Document Management

### `docs add <filepath>`
Add a new document to the managed collection.

**What it does:**
- Copies file to appropriate `test_documents/` subdirectory
- Creates database record with auto-detected metadata
- Prompts for manual metadata entry via REPL

**Example:**
```bash
docs add /Downloads/contract.pdf
# → Copies to test_documents/pdf/contract.pdf
# → Opens REPL for metadata entry
```

### `docs list [options]`
Display all documents in a table format.

**Options:**
- `--limit N`: Show only first N documents
- `--type TYPE`: Filter by file type
- `--labels`: Show label column

**Example:**
```bash
docs list
docs list --type pdf --limit 10
```

### `docs show <id>`
Display detailed information for a specific document.

**Example:**
```bash
docs show 47
# Shows: filepath, labels, notes, all metadata
```

## Metadata Editing

### `docs edit <id>`
Open full REPL editor for a document's metadata.

**Example:**
```bash
docs edit 47
# → Interactive editor for all fields
```

### `docs label <id> <add|remove> <label>`
Quick label management.

**Examples:**
```bash
docs label 47 add contract
docs label 47 remove sample
```

### `docs note <id> <text>`
Set the notes field for a document.

**Example:**
```bash
docs note 47 "Corporate contract template from legal team"
```

### `docs set <id> <field> <value>`
Set any metadata field directly.

**Fields:**
- `requires_ocr`: yes, no, unknown
- `has_visual_elements`: yes, no, unknown  
- `content_complexity`: simple, structured, mixed, unknown

**Examples:**
```bash
docs set 47 requires_ocr no
docs set 47 content_complexity structured
docs set 47 has_visual_elements yes
```

## Querying and Filtering

### `docs find <query> [options]`
Find documents matching a query expression.

**Query syntax:**
```
field:value                    # Exact match
field:(value1 OR value2)      # Multiple values
field1:value1 AND field2:value2  # Boolean AND
NOT field:value               # Negation
(expression1) OR (expression2)   # Grouping
```

**Supported fields:**
- `type`: pdf, docx, txt, xlsx, etc. (derived from MIME type)
- `extension`: .pdf, .docx, .txt (from filename)
- `mime`: application/pdf, text/plain, etc. (detected from content)
- `label`: Any user-defined label
- `requires_ocr`: yes, no, unknown
- `has_visual_elements`: yes, no, unknown
- `content_complexity`: simple, structured, mixed, unknown
- `size`: Ranges like `>1MB`, `<100KB`

**Options:**
- `--export FORMAT`: Export results (paths, json, csv)
- `--count`: Show only the count of matching documents

**Examples:**
```bash
docs find type:pdf
docs find "label:legal AND requires_ocr:no"
docs find "type:(pdf OR docx) AND label:sample"
docs find "extension:.pdf AND mime:application/pdf"  # Verify file integrity
docs find "NOT label:processed"
docs find type:pdf --export paths
docs find label:sample --export json
```

## Export Formats

### `--export paths`
Output file paths, one per line (suitable for piping to other commands).

### `--export json`
Output JSON array with full metadata for each document.

### `--export csv`
Output CSV format suitable for spreadsheet analysis.

## Administrative Commands

### `docs init [path]`
Initialize a new document database.

**Example:**
```bash
docs init                    # Use current directory
docs init /path/to/project   # Specify project directory
```

### `docs validate`
Check integrity of all managed files.

**What it does:**
- Verifies all database files exist on disk
- Checks file checksums for modifications
- Reports any inconsistencies

### `docs cleanup`
Remove database entries for missing files.

**Use when:** Files have been manually deleted from `test_documents/` directory.

### `docs stats`
Show database statistics.

**Example output:**
```
Total documents: 156
File types: PDF (89), DOCX (34), TXT (21), OTHER (12)
Labels: legal (45), sample (23), processed (67)
Needs OCR: 12 documents
Extension/MIME mismatches: 3 documents
```

## Configuration

### Database Location
By default, `documents.db` is created in the current directory. Set `DOCS_DB_PATH` environment variable to override:

```bash
export DOCS_DB_PATH=/path/to/my/documents.db
docs list
```

### Test Documents Directory
By default, files are stored in `test_documents/` relative to the database. Set `DOCS_FILES_DIR` to override:

```bash
export DOCS_FILES_DIR=/shared/test_files
docs add contract.pdf  # → Stored in /shared/test_files/pdf/contract.pdf
```

## Usage Patterns

### Adding a batch of documents
```bash
for file in /Downloads/*.pdf; do
    docs add "$file"
done
```

### Creating an evaluation dataset
```bash
# Find candidates
docs find "type:pdf AND label:sample" --count

# Export for pipeline
docs find "type:pdf AND label:sample" --export paths > eval_files.txt

# Mark as used (Note: this syntax needs refinement in implementation)
for id in $(docs find "type:pdf AND label:sample" --format ids); do
    docs label $id add evaluated
done
```

### Organizing by project
```bash
# Label documents by project
docs label 47 add project_alpha
docs label 48 add project_alpha

# Find all project documents
docs find label:project_alpha
```