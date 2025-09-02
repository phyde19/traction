# Claude Notes - Project Orientation

## What We're Building
A CLI-based document organization system for RAG/search evaluation pipelines. Think "library catalog for test documents" - helps you track, label, and systematically select documents for evaluation workflows.

## Core Problem
When developing document parsing/RAG systems, you accumulate test files but lose track of what each contains and which are good for specific test scenarios. Manual file selection becomes chaotic.

## Our Solution Philosophy

### Manual Control Over Automation
- System only auto-detects file properties that can't be wrong (size, MIME type, checksum)
- All semantic metadata (OCR needs, complexity, purpose) controlled by user via interactive prompts
- **Manual control prioritized** - visibility, quick lookups, and easy updating over opaque automation
- Future automation should be transparent, overridable, and ergonomic rather than rigid

### Self-Contained & Portable
- Documents copied to managed `test_documents/` directory structure
- SQLite database travels with documents
- Zip folder = complete portable project

### CLI-First Design
- Interactive REPL for metadata entry during document addition
- Boolean query language for flexible filtering
- Export formats designed for pipeline integration
- **No web UI planned** - adds complexity we don't need

## Key Workflow
```bash
docs add /path/to/contract.pdf  # Copies file, prompts for metadata
docs find "type:pdf AND requires_ocr:no"  # Boolean queries
docs find "label:sample" --export paths > test_files.txt  # Pipeline export
```

## Documentation Map

### Primary Reference (Most Important)
- **`architecture.md`** - Authoritative system design and philosophy
- **`_docs/system-design.md`** - Complete technical specification
- **`_docs/implementation-strategy.md`** - Technology stack and development plan

### Reference Documentation  
- **`_docs/README.md`** - Overview and quick start
- **`_docs/cli-reference.md`** - Complete command reference
- **`planning.md`** - Document type taxonomy (still relevant)

## Technology Stack (Decided)
- **CLI**: Click framework
- **Database**: SQLite + SQLAlchemy Core (not full ORM)
- **MIME Detection**: python-magic
- **File Operations**: Built-in pathlib + shutil
- **No containerization** - native Python installation

## Database Schema (Key Fields)
```sql
-- Auto-detected fields
filename, filepath, file_extension, mime_type, file_type, file_size, checksum

-- Manual metadata fields  
notes, requires_ocr, has_visual_elements, content_complexity

-- Labels (many-to-many via junction table)
```

## Development Preferences & Constraints

### What We Value
- **Simplicity over features** - focused solution
- **Manual control over automation** - human judgment trumps algorithms
- **Transparency** - always show what's happening
- **Self-contained** - no external services or complex setup

### What We Explicitly Don't Want (Initially)
- Opaque or rigid automation that can't be easily reviewed/corrected
- Full-text search or document indexing (complexity vs benefit)
- Web interfaces or complex UIs
- Multi-user features or permissions
- Document conversion/processing features

### Future Automation Principles
- Must be transparent (show what was detected and why)
- Must be easily overridable by user
- Must prioritize ergonomic editing over automated accuracy
- Should enhance rather than replace manual control

### Code Quality Approach
- Clear separation of concerns (`cli/`, `core/`, `utils/`)
- Comprehensive error handling with helpful messages
- Good test coverage but pragmatic
- Documentation that actually helps

## Current Status: Phase 2 CLI Framework Complete ✅
- ✅ **Phase 1: Core Foundation** - Database, file ops, document service (24/24 tests passing)
- ✅ **Phase 2: CLI Framework** - Click app with full command set working
- 🚧 **Ready for testing and Phase 3** (Query system)

## What We've Built (Production Ready)

### Core Services (rag_docs/core/)
- **database.py**: SQLAlchemy 2.0 with proper transactions, health checks, thread safety
- **file_manager.py**: MIME detection, checksums, managed storage with deduplication  
- **document.py**: Full CRUD service layer with transactional operations

### CLI Interface (rag_docs/cli/)
- **main.py**: Click app with context management, error handling, logging
- **commands.py**: Full command set - add, list, show, edit, delete, labels, etc.
- **utils/repl.py**: Interactive metadata entry with validation and confirmation

### Working Commands
```bash
docs init                    # ✅ Creates database + storage directories
docs add /path/file.pdf      # ✅ Interactive metadata entry + file copy
docs list                    # ✅ Shows all documents with pagination
docs show 42                 # ✅ Full document details
docs edit 42                 # ✅ Interactive metadata updates
docs delete 42               # ✅ With confirmation prompts
docs stats                   # ✅ Database statistics
docs validate                # ✅ File integrity checking
```

### Test Coverage
- **24/24 tests passing** including integration tests with real file I/O
- Tests cover: database ops, file analysis, MIME detection, full workflows
- Automated tests create temporary files but no permanent test documents yet

## File Structure Status
```
rag/
├── rag_docs/                    # ✅ Main package
│   ├── core/                   # ✅ Business logic (complete)
│   ├── cli/                    # ✅ Click commands (complete)  
│   └── utils/                  # ✅ REPL helpers (complete)
├── tests/                      # ✅ Comprehensive test suite
├── _docs/                      # ✅ Technical documentation
├── documents.db                # ✅ Created by CLI init
├── test_documents/             # ✅ Created by CLI init (empty)
├── pyproject.toml             # ✅ With CLI entry point
└── claude-notes.md            # ✅ This file
```

## How to Run the CLI
```bash
# Development mode (what we use now)
PYTHONPATH=/home/phyde19/dev/rag uv run python -m rag_docs.cli.main --help

# Key commands to test
PYTHONPATH=/home/phyde19/dev/rag uv run python -m rag_docs.cli.main init
PYTHONPATH=/home/phyde19/dev/rag uv run python -m rag_docs.cli.main stats
```

## Implementation Phases
1. **Phase 1**: Core Foundation ✅ 
2. **Phase 2**: CLI Framework ✅
3. **Phase 3**: Query System - Boolean query parser, `find` command, exports
4. **Phase 4**: Container & Deployment - Dockerfile, environment configs
5. **Phase 5**: Polish & Admin - Advanced features, documentation

## Next Steps for Testing
1. Create some real test documents in project for manual testing
2. Test full workflow: `docs add` → metadata entry → `docs list/show`
3. Test all command variations with real files
4. Start Phase 3: Query system with boolean expressions

## Technical Decisions Made
- **No packaging complexity**: Using PYTHONPATH for development (no pip install -e)
- **SQLAlchemy 2.0**: Fixed text() wrapping for raw SQL, updated imports
- **Click architecture**: Commands registered via function to avoid circular imports
- **Manual control prioritized**: Interactive REPL for all metadata, minimal automation

## Key Quality Features Built
- **Transactional safety**: Failed operations clean up managed files automatically
- **Error handling**: Comprehensive with verbose mode for debugging  
- **User experience**: Clear prompts, confirmations, helpful error messages
- **File integrity**: Checksums, validation, mismatch detection between extension/MIME
- **Production ready**: Logging, health checks, proper exception types

## Quick Context for New Sessions
The system is **working and ready for testing**. Core foundation (Phase 1) and CLI framework (Phase 2) are complete with 24/24 tests passing. All basic document operations work through the CLI. Next step is either testing with real files or building the query system (Phase 3).