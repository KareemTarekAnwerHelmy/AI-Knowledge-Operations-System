# AI Knowledge Operations System: Test & Implementation Plan

This document outlines the steps to verify the functionality of the system and ensure all end-to-end flows are working correctly.

## 1. Environment Verification

Before testing, ensure the stack is correctly configured and running.

- [ ] **Docker Containers**: All containers should be `healthy`.
  ```bash
  docker ps
  ```
- [ ] **Environment Variables**: Verify `OPENAI_API_KEY` is set in `infra/.env`.
- [ ] **Database Migrations**: Ensure tables are created.
  ```bash
  docker exec aios_backend alembic upgrade head
  ```

## 2. API Endpoints Connectivity

Verify basic connectivity to all major service components.

| Service | Endpoint | Method | Expected Response |
| :--- | :--- | :--- | :--- |
| Backend | `/health` | GET | `{"status": "healthy", ...}` |
| ChromaDB | `/api/v1/heartbeat` | GET | Heartbeat timestamp |
| Frontend | `/` | GET | HTML content (Next.js app) |

## 3. End-to-End Flow Testing

### A. Document Ingestion Flow
1. **Upload File**: Upload a PDF or TXT file.
   ```bash
   curl -X POST -F "files=@your_file.pdf" http://localhost:8000/api/v1/ingest/files
   ```
2. **Monitor Ingestion**: Check the document status.
   ```bash
   curl http://localhost:8000/api/v1/docs
   ```
   *Expected*: Status should transition from `pending` -> `processing` -> `done`.
3. **Verify Background Tasks**: Check Celery logs if stuck.
   ```bash
   docker logs aios_celery
   ```

### B. RAG Query Flow
1. **Submit Query**: Ask a question related to the uploaded document.
   ```bash
   curl -X POST -H "Content-Type: application/json" \
        -d '{"question": "What is the main topic of the document?"}' \
        http://localhost:8000/api/v1/ai/query
   ```
2. **Verify Response**:
   *   [ ] Answer is relevant.
   *   [ ] Citations point to valid chunks.
   *   [ ] Confidence score is provided.

### C. Insight Generation Flow
1. **Trigger Insights**: (Insights are generated periodically or after ingestion).
2. **Check Insights**:
   ```bash
   curl http://localhost:8000/api/v1/ai/insights
   ```
3. **Dismiss Insight**:
   ```bash
   curl -X POST http://localhost:8000/api/v1/ai/insights/1/dismiss
   ```

## 4. Troubleshooting Guide

| Issue | Potential Cause | Fix |
| :--- | :--- | :--- |
| `Internal Server Error` | Database relation missing | Run `alembic upgrade head` |
| `Enum Error` | Uppercase/Lowercase mismatch | Verify `DocStatus` and `SourceType` in code |
| `Chroma Connectivity` | Hostname/Port mismatch | Verify `CHROMA_URL` in docker-compose |
| `Celery Task Pending` | Worker not running | Check `aios_celery` status |

---
*Created on: 2026-04-27*
