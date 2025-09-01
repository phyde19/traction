# Implementation Strategy

## Core Libraries & Technology Stack

### CLI Framework
**Recommendation: Click**
```python
# pip install click
import click

@click.command()
@click.argument('filepath')
def add(filepath):
    """Add a document to the collection."""
    pass
```

**Why Click over alternatives:**
- **vs argparse**: Better UX, automatic help generation, parameter validation
- **vs typer**: Click is more mature, simpler for our use case
- **vs fire**: Click gives us more control over the CLI interface
- Built-in support for colors, prompts, progress bars
- Excellent documentation and community support

### Database Layer
**Recommendation: SQLite with sqlite3 (built-in) + SQLAlchemy Core**
```python
# Built-in: sqlite3
# pip install sqlalchemy
from sqlalchemy import create_engine, text
```

**Why this combination:**
- **sqlite3**: Built into Python, no external dependencies
- **SQLAlchemy Core**: Query builder, connection pooling, but not full ORM overhead
- **vs raw sqlite3**: Better query building, parameter binding, connection management
- **vs full SQLAlchemy ORM**: Less complexity, more direct control
- **vs other ORMs (Django, Peewee)**: Lighter weight for our focused use case

### File Operations
**Recommendation: pathlib (built-in) + shutil (built-in)**
```python
from pathlib import Path
import shutil

# File operations
source = Path('/Downloads/contract.pdf')
dest = Path('test_documents/pdf/contract.pdf')
shutil.copy2(source, dest)
```

**Why built-in libraries:**
- No external dependencies for basic file operations
- pathlib provides clean, cross-platform path handling
- shutil handles file copying with metadata preservation

### MIME Type Detection
**Recommendation: python-magic**
```python
# pip install python-magic
import magic

mime_type = magic.from_file('/path/to/file', mime=True)
```

**Why python-magic:**
- Most reliable content-based MIME detection
- Uses libmagic under the hood (same as Unix `file` command)
- **vs mimetypes (built-in)**: Content-based vs extension-based detection
- **Dependency note**: Requires libmagic system library

### Interactive REPL/Prompts
**Recommendation: click.prompt + rich (optional)**
```python
# Click built-in prompts
import click

labels = click.prompt('Labels (comma-separated)')
ocr_required = click.confirm('Requires OCR?', default=False)

# Rich for enhanced display (optional)
# pip install rich
from rich.console import Console
from rich.table import Table
```

**Why this approach:**
- Click prompts integrate well with CLI framework
- Rich provides beautiful terminal output (optional enhancement)
- **vs inquirer/questionary**: Simpler for our needs, fewer dependencies

## Containerization Strategy

### Recommendation: Hybrid Approach (Native + Container Support)

**Primary deployment: Native Python**
- Development and compatible systems use standard `pip install`
- Faster iteration, direct file system access
- Simpler for local development

**Container deployment for enterprise/legacy systems**
- **Old SQLite versions**: Enterprise RHEL systems often have SQLite 3.20-3.35 which cause compatibility issues
- **System dependency conflicts**: Avoids libmagic installation issues
- **Guaranteed environment**: Same Python + SQLite + libraries regardless of host system
- **Deployment consistency**: Build once, run on any Docker-capable system

### Container Implementation Plan

**Dockerfile**
```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Install application
COPY . /app
WORKDIR /app
RUN pip install .

# Container should be stateless - all data in mounted volumes
ENTRYPOINT ["docs"]
```

**Usage patterns:**
```bash
# Native installation
pip install rag-docs
docs add /path/to/file.pdf

# Container installation (for problematic systems)
docker run -v $(pwd)/documents:/app/test_documents -v $(pwd):/workspace rag-docs add file.pdf
```

**Why containers make sense here:**
- **SQLite version isolation**: Container bundles recent SQLite, avoiding host system issues
- **Enterprise deployment reality**: Many RHEL/CentOS systems have dependency conflicts
- **File-based design is container-friendly**: No network services to manage
- **Volume mounting preserves portability**: Database and documents stay on host filesystem

### Distribution Options
**Development/Compatible Systems:**
- **Python wheel**: `pip install rag-docs`
- **Homebrew formula** (macOS): `brew install rag-docs` 
- **Standalone binary**: PyInstaller for zero-dependency distribution

**Enterprise/Legacy Systems:**
- **Container image**: `docker pull rag-docs`
- **Container registry**: Push to internal registry for air-gapped systems
- **Offline container**: `docker save/load` for systems without registry access

## Project Structure

```
rag/
├── pyproject.toml          # Project config, dependencies
├── rag_docs/               # Main package
│   ├── __init__.py
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── main.py         # Click app entry point
│   │   ├── add.py          # docs add command
│   │   ├── find.py         # docs find command
│   │   └── admin.py        # docs init, validate, etc.
│   ├── core/
│   │   ├── __init__.py
│   │   ├── database.py     # SQLAlchemy setup, models
│   │   ├── document.py     # Document operations
│   │   ├── query.py        # Query parsing and execution
│   │   └── file_manager.py # File operations, MIME detection
│   └── utils/
│       ├── __init__.py
│       ├── repl.py         # Interactive metadata entry
│       └── validation.py   # File integrity, validation
├── tests/
│   ├── test_cli/
│   ├── test_core/
│   └── fixtures/           # Sample test files
├── test_documents/         # Managed document storage
└── _docs/                  # Documentation
```

## Dependency Management

### Core Dependencies (Required)
```toml
[project]
dependencies = [
    "click>=8.0",           # CLI framework
    "sqlalchemy>=2.0",      # Database layer
    "python-magic>=0.4",    # MIME type detection
]
```

### Optional Dependencies
```toml
[project.optional-dependencies]
rich = ["rich>=13.0"]       # Enhanced terminal output
dev = [
    "pytest>=7.0",
    "pytest-cov",
    "black",
    "ruff",
]
```

### System Dependencies
- **libmagic**: Required by python-magic
  - macOS: `brew install libmagic`
  - Ubuntu/Debian: `apt-get install libmagic1`
  - RHEL/CentOS: `yum install file-devel`

## Development Workflow

### Environment Setup
```bash
# Using uv (already initialized)
uv add click sqlalchemy python-magic
uv add --dev pytest black ruff

# Or traditional pip
pip install -e ".[dev]"
```

### Testing Strategy
- **Unit tests**: Core logic (document operations, query parsing)
- **Integration tests**: Database operations, file operations
- **CLI tests**: Click's testing utilities
- **Fixture files**: Small test documents for each file type

### Code Quality
```bash
# Formatting
black rag_docs/

# Linting  
ruff check rag_docs/

# Testing
pytest tests/ --cov=rag_docs
```

## Implementation Phases

### Phase 1: Core Foundation
- [ ] Database schema and connection
- [ ] Basic file operations (copy, MIME detection)  
- [ ] Document model and CRUD operations

### Phase 2: CLI Framework
- [ ] Click app structure
- [ ] `docs init` command
- [ ] `docs add` command with REPL
- [ ] `docs list` and `docs show` commands

### Phase 3: Query System
- [ ] Query parser for boolean expressions
- [ ] `docs find` command
- [ ] Export functionality (paths, json, csv)

### Phase 4: Container & Deployment
- [ ] Dockerfile for enterprise deployment
- [ ] Container volume handling for database/documents
- [ ] Environment variable configuration (DB_PATH, etc.)
- [ ] Container-native CLI wrapper scripts

### Phase 5: Polish & Admin
- [ ] `docs validate`, `docs cleanup`, `docs stats`
- [ ] Error handling and user feedback
- [ ] Documentation and deployment guides

## Container Configuration Strategy

**Environment Variables:**
- `DOCS_DB_PATH`: Database file location (default: `/app/test_documents/documents.db`)
- `DOCS_FILES_DIR`: Document storage directory (default: `/app/test_documents`)

**Volume Mounting:**
```bash
# Typical usage - mount workspace directory
docker run -v $(pwd):/workspace -w /workspace rag-docs add file.pdf

# Advanced usage - separate database and documents
docker run -v /host/docs:/app/test_documents -v /host/db:/app/db rag-docs find "type:pdf"
```

This hybrid approach provides development speed for compatible systems while ensuring deployment success on problematic enterprise environments.