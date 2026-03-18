"""
Tests for POST /v1/process

INTEGRATION TESTS (FastAPI TestClient, mocked LabelExtractor)
--------------------------------------------------------------
- Uploading a supported image type (image/png, image/jpeg) reaches the extractor
  and returns 200 with a valid ProcessResponse body

- Uploading an unsupported content-type (e.g. application/pdf) returns 415

- When the extractor returns status="error", the endpoint still returns 200
  (errors are domain-level, not HTTP-level) with error field set

- When the extractor returns status="empty", response reflects that

- /health returns {"status": "ok"} without requiring any service to be up
"""
