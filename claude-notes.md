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

## Current Status
- ✅ Complete system design and architecture
- ✅ Technology stack decisions
- ✅ Documentation structure established
- 🚧 Ready to start Phase 1 implementation (database schema + core operations)

## Implementation Phases
1. **Core Foundation** - Database schema, file operations, document model
2. **CLI Framework** - Click app, `add`/`list`/`show` commands
3. **Query System** - Boolean query parser, `find` command, exports
4. **Polish & Admin** - Validation, cleanup, stats, error handling

## Quick Context for New Sessions
If starting fresh, read `architecture.md` first for the complete vision, then `_docs/system-design.md` for technical details. The system is designed to be **simple, manual, and focused** - resist feature creep and keep it CLI-focused.