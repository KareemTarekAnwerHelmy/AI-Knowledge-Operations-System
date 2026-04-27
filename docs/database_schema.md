# Database Schema

The AI Knowledge Operations System uses PostgreSQL for metadata, exact keyword search, and relational mapping, while leveraging ChromaDB strictly for dense vector storage.

## ER Diagram

```mermaid
erDiagram
    DOCUMENTS ||--o{ CHUNKS : contains
    DOCUMENTS {
        Integer id PK
        String title
        Enum source_type "pdf, txt, other"
        String file_path
        Enum status "pending, processing, done, failed"
        String checksum "SHA-256 for deduplication"
        JSONB metadata
        DateTime created_at
        DateTime updated_at
    }

    CHUNKS {
        Integer id PK
        Integer doc_id FK
        Integer chunk_index
        Text content
        TSVector search_vector "PostgreSQL Full-Text Search"
        String chroma_id "UUID mapping to ChromaDB"
        Integer token_count
        JSONB metadata
    }

    INSIGHTS {
        Integer id PK
        Enum type "frequent_issue, conflict, gap, decision"
        Text summary
        JSONB evidence "Contains chunk_ids and explanations"
        String severity "high, medium, low"
        Boolean is_dismissed
        DateTime generated_at
    }
```

## Tables Details

### `documents`
Stores metadata about uploaded files or scraped URLs.
- **`id`**: Primary key.
- **`status`**: State machine (`pending` -> `processing` -> `done` or `failed`).
- **`checksum`**: Ensures identical files are rejected instantly during upload.
- **`metadata`**: Flexible JSON block (e.g., file size, author, original URL).

### `chunks`
Stores semantic breaks of document text.
- **`doc_id`**: Foreign key to `documents`.
- **`content`**: The raw text block (e.g., 512 tokens with 50 token overlap).
- **`search_vector`**: A PostgreSQL `tsvector` column configured with English dictionary stemming for high-speed keyword queries.
- **`chroma_id`**: The strict 1:1 mapping ID that connects this relational row to the 1536-dimensional vector stored inside ChromaDB.

### `insights`
Stores proactively generated knowledge observations.
- **`type`**: The category of the AI insight.
- **`evidence`**: A JSON payload that explicitly lists which `chunk_ids` the LLM used to make its deduction, allowing the UI to link directly back to the source text.
- **`is_dismissed`**: Allows users to acknowledge and hide the insight from the dashboard.
