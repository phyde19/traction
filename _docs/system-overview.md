# What We're Building

## The Problem
You have a folder of test documents (PDFs, Word docs, text files, etc.). You want to run parsing/RAG experiments, but selecting which documents to include in each test is manual and error-prone. You end up with:
- Forgetting what's in each file
- Manually copying file paths into scripts
- No systematic way to test "all PDFs that need OCR" or "small text files only"
- Losing track of which documents worked well in previous tests

## The Solution
A simple database that tracks your documents and lets you filter/select them programmatically.

**Core workflow:**
1. Point the system at your documents folder → it scans and catalogs everything
2. Query for document sets: "give me all small PDFs" or "documents tagged as 'good examples'"
3. Export file paths or metadata for your eval pipeline

## What Gets Stored

For each document file:
```python
{
    "filepath": "/path/to/contract.pdf",
    "file_type": "pdf", 
    "requires_ocr": False,  # detected automatically
    "has_visual_elements": True,  # tables, charts, etc.
    "content_complexity": "structured",  # simple|structured|mixed
    "size_category": "medium",
    
    # Plus any custom metadata you add:
    "language": "english",
    "source": "legal_team", 
    "tags": ["contracts", "sample_data"]
}
```

## How You Use It

**Adding documents:**
```python
db.scan_directory("./test_documents")  # Auto-detects file characteristics
```

**Finding documents:**
```python
# Simple filters
db.query("file_type:pdf")
db.query("requires_ocr:true") 
db.query("size:small AND file_type:txt")

# Your custom metadata
db.query("tag:contracts AND language:english")
```

**Using results in pipelines:**
```python
docs = db.query("file_type:pdf AND size:small")
for doc in docs:
    result = my_parser.parse(doc.filepath)
    # Store results back for future filtering
    db.set_metadata(doc.id, "parser_worked", result.success)
```

## Key Design Decisions

**SQLite database** - Simple, no server needed, easy to backup/version
**Flexible metadata** - Key-value pairs, not rigid schema
**Interface-agnostic core** - Build the logic first, add CLI/web UI later
**Auto-detection** - System figures out file characteristics, you don't have to

## What We Won't Build (Initially)

- File content indexing (full-text search)
- Document conversion/processing 
- Complex workflow management
- Multi-user permissions
- Web scraping/remote file handling

These might make sense later, but they're not needed for the core problem.