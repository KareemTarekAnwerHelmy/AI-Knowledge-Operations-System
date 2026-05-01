# Architecture — AI Knowledge Operations System

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (Next.js 14)                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐     │
│  │Dashboard │  │  Chat    │  │Documents │  │     Insights         │     │
│  │  Page    │  │  Page    │  │  Page    │  │     Dashboard        │     │
│  └──────────┘  └────┬─────┘  └────┬─────┘  └──────────┬───────────┘     │
│                     │SSE          │REST               │REST             │
└─────────────────────┼─────────────┼───────────────────┼────────────────┘
                      │             │                   │
                      ▼             ▼                   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       BACKEND (FastAPI + Uvicorn)                       │
│                                                                         │
│  ┌─────────────────────────── API Layer ────────────────────────────┐   │
│  │  POST /ingest/files  │  POST /ai/query  │  GET /ai/insights      │   │
│  │  POST /ingest/source │  POST /ai/query/stream │                  │   │
│  │  GET  /docs          │  GET  /docs/:id  │  POST /insights/dismiss│   │
│  └──────────┬───────────┴────────┬─────────┴──────────┬─────────────┘   │
│             │                    │                    │                 │
│  ┌──────────▼──────────┐  ┌─────▼──────────────┐  ┌──▼──────────────┐   │
│  │  Ingestion Service  │  │   AI Query Service │  │ Insight Service │   │
│  │  ┌──────────────┐   │  │   ┌────────────┐   │  │                 │   │
│  │  │  Extractor   │   │  │   │  Rewriter  │   │  │  Cluster +      │   │
│  │  │  (PyMuPDF)   │   │  │   │  (GPT-4o)  │   │  │  LLM Extract    │   │
│  │  └──────┬───────┘   │  │   └──────┬─────┘   │  │  (GPT-4o)       │   │
│  │  ┌──────▼───────┐   │  │   ┌──────▼─────┐   │  │                 │   │
│  │  │   Chunker    │   │  │   │ Retrieval  │   │  └────────┬────────┘   │
│  │  │ (512t/50ov)  │   │  │   │  Service   │   │           │            │
│  │  └──────┬───────┘   │  │   │ ┌────────┐ │   │           │            │
│  │  ┌──────▼───────┐   │  │   │ │Vector  │ │   │           │            │
│  │  │   Embedder   │   │  │   │ │Search  │ │   │           │            │
│  │  │ (emb-3-sm)   │   │  │   │ │(Chroma)│ │   │           │            │
│  │  └──────┬───────┘   │  │   │ ├────────┤ │   │           │            │
│  │         │           │  │   │ │Keyword │ │   │           │            │
│  │         │           │  │   │ │Search  │ │   │           │            │
│  │         │           │  │   │ │(PG FTS)│ │   │           │            │
│  │         │           │  │   │ ├────────┤ │   │           │            │
│  │         │           │  │   │ │  RRF   │ │   │           │            │
│  │         │           │  │   │ │ Fusion │ │   │           │            │
│  │         │           │  │   │ └────────┘ │   │           │            │
│  │         │           │  │   └──────┬─────┘   │           │            │
│  │         │           │  │   ┌──────▼─────┐   │           │            │
│  │         │           │  │   │  Context   │   │           │            │
│  │         │           │  │   │  Builder   │   │           │            │
│  │         │           │  │   └──────┬─────┘   │           │            │
│  │         │           │  │   ┌──────▼─────┐   │           │            │
│  │         │           │  │   │ Generator  │   │           │            │
│  │         │           │  │   │ (GPT-4o)   │   │           │            │
│  │         │           │  │   └────────────┘   │           │            │
│  └─────────┼───────────┘  └────────────────────┘           │            │
│            │                                               │            │
└────────────┼───────────────────────────────────────────────┼────────────┘
             │                                               │
     ┌───────┼───────────────────────────────────────────────┼───────┐
     │       │              ASYNC WORKERS (Celery)           │       │
     │  ┌────▼─────────────┐                   ┌─────────────▼────┐  │
     │  │ process_document │                   │generate_insights │  │
     │  │  (on upload)     │                   │  (every 6h)      │  │
     │  └──────────────────┘                   └──────────────────┘  │
     └───────────────────────────────────────────────────────────────┘
             │                                               │
     ┌───────┼───────────────┐    ┌──────────────────────────┼───────┐
     │       ▼               │    │                          ▼       │
     │  ┌──────────┐         │    │  ┌───────────────────────────┐   │
     │  │PostgreSQL│         │    │  │        ChromaDB           │   │
     │  │   15     │         │    │  │   (Vector Store)          │   │
     │  │          │         │    │  │   cosine similarity       │   │
     │  │ • docs   │         │    │  │   HNSW index              │   │
     │  │ • chunks │         │    │  └───────────────────────────┘   │
     │  │ • insights         │    │                                  │
     │  │ • FTS index        │    │  ┌───────────────────────────┐   │
     │  └──────────┘         │    │  │        Redis              │   │
     │                       │    │  │   (Celery Broker)         │   │
     └───────────────────────┘    │  └───────────────────────────┘   │
                                  └──────────────────────────────────┘

```

## Data Flow

### Ingestion Pipeline

```
User uploads file(s)
        │
        ▼
POST /api/v1/ingest/files
        │
        ├─ Validate file type (PDF/TXT only)
        ├─ Compute SHA-256 checksum
        ├─ Check for duplicate (by checksum)
        ├─ Save file to disk
        ├─ Create Document record (status=PENDING)
        └─ Dispatch Celery task
              │
              ▼
      process_document (async)
              │
              ├─ Update status → PROCESSING
              ├─ Extract text (PyMuPDF for PDF, plaintext for TXT)
              ├─ Chunk (512 tokens, 50 overlap, sentence-aware)
              ├─ Embed (text-embedding-3-small, batch=100)
              ├─ Store chunks → PostgreSQL
              ├─ Upsert embeddings → ChromaDB
              └─ Update status → DONE (or FAILED on error)
```

### Query Pipeline (RAG)

```
User asks question
        │
        ▼
POST /api/v1/ai/query
        │
        ├─ Step 1: Query Rewriting (GPT-4o)
        │   └─ Expand abbreviations, add synonyms, make specific
        │
        ├─ Step 2: Hybrid Retrieval
        │   ├─ Vector search: ChromaDB top-10 (cosine similarity)
        │   ├─ Keyword search: PostgreSQL FTS top-10 (ts_rank_cd)
        │   └─ Merge: Reciprocal Rank Fusion (k=60)
        │
        ├─ Step 3: Filter & Rank
        │   ├─ Normalize RRF scores to [0,1]
        │   ├─ Filter below 0.7 threshold
        │   └─ Keep top 5 chunks
        │
        ├─ Step 4: Context Building
        │   └─ Format chunks with [Source N] references (~6000 tokens max)
        │
        └─ Step 5: Answer Generation (GPT-4o)
            ├─ System prompt enforces citation rules
            ├─ Temperature 0.2 for factual accuracy
            └─ Parse: answer, confidence, reasoning
                    │
                    ▼
            Response: { answer, sources[], confidence, reasoning }
```

### Insight Generation

```
Celery Beat (every 6 hours)
        │
        ▼
generate_insights task
        │
        ├─ Fetch recent chunks (last 24h)
        ├─ Build analysis context (up to 100 chunks)
        ├─ LLM extraction (GPT-4o):
        │   ├─ Frequent issues
        │   ├─ Contradictions/conflicts
        │   ├─ Knowledge gaps
        │   └─ Decision patterns
        └─ Store insights → PostgreSQL
```

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Hybrid retrieval (vector + FTS + RRF)** | Vector search alone misses exact keyword matches; FTS alone misses semantic similarity. RRF merges both without needing score calibration. |
| **Sentence-aware chunking** | Splitting mid-sentence degrades both embedding quality and LLM context comprehension. |
| **Checksum deduplication** | Prevents redundant processing and storage when the same file is uploaded twice. |
| **Query rewriting** | User queries are often vague or use abbreviations. Rewriting improves retrieval recall significantly. |
| **Celery for async processing** | Document ingestion can take 10-60s; async processing prevents API timeouts. |
| **SSE streaming** | Users see answers as they generate, improving perceived latency from 5-15s to near-instant. |
| **PostgreSQL GIN FTS index** | Enables fast keyword search without a separate search engine (Elasticsearch). |
| **ChromaDB with cosine space** | Cosine similarity is standard for text embeddings; ChromaDB is simple for local dev with Pinecone-compatible interface. |
| **6-hour insight cycle** | Frequent enough to catch patterns, infrequent enough to avoid API cost overhead. |
| **Context token budget (6000)** | Leaves room for system prompt (~500 tokens) and response (~2000 tokens) within GPT-4o's context window. |

## Security Considerations

- All secrets via environment variables (never in code)
- CORS restricted to localhost:3000 (frontend)
- File upload validation (PDF/TXT only)
- Request-scoped logging with unique IDs for audit trails
- Celery tasks use `acks_late=True` for reliability
