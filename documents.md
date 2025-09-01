# Document Classification & Tracking

## Metadata Schema for Test Files

Each representative file should be tracked with the following attributes:

### Core Properties
- **filename**: Original filename with extension
- **encoding**: `text` | `binary` 
- **file_type**: Extension-based type (pdf, docx, txt, etc.)
- **size_category**: `small` | `medium` | `large` (for testing scalability)

### Content Structure
- **has_visual_elements**: `true` | `false` (tables, charts, diagrams)
- **requires_ocr**: `true` | `false` (scanned/image-based content)
- **text_complexity**: `simple` | `structured` | `mixed` 
  - simple: plain text, basic formatting
  - structured: tables, forms, clear sections
  - mixed: combination of text, images, complex layouts

### Processing Approach
- **primary_strategy**: `direct_text` | `ocr_required` | `hybrid` | `structured_extraction`
- **special_handling**: Array of tags like `["tables", "forms", "multilingual", "handwriting"]`

## File Organization Structure
```
test_documents/
├── binary/
│   ├── pdf/
│   │   ├── text_based/
│   │   ├── image_based/
│   │   ├── mixed_content/
│   │   └── form_structured/
│   ├── office/
│   └── images/
└── text/
    ├── plain/
    ├── markup/
    ├── data/
    └── email/
```

## Metadata Storage
JSON file per document with standardized schema for automated processing and testing.