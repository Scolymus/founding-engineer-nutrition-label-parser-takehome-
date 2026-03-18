# System Architecture

This document covers the production infrastructure: how the pipeline is served, where data is stored, how heavy workloads are distributed, and what operational concerns apply. For pipeline internals see [TECHNICAL.md](./TECHNICAL.md). For the problem analysis see [README.md](./README.md).

---

## Overview

```
          ┌─────────────┐
          │   Client    │
          └──────┬──────┘
       pre-signed│          ┌─────────────┐
        PUT URL  │    ┌────►│   S3 / GCS  │ image storage
                 │HTTPS     └──────┬──────┘
          ┌──────▼──────┐         │ fetch on processing
          │   FastAPI   │  auth, rate limiting, validation
          └──────┬──────┘
  ┌──────────────┼──────────────┐
  │              │              │
┌─▼──────┐ ┌────▼─────┐ ┌──────▼─────┐
│ Redis  │ │  Celery  │ │ PostgreSQL │
│ Cache  │ │ Workers  │ │ + pgvector │
└────────┘ └────┬─────┘ └────────────┘
                │
   ┌────────────┼─────────────┐
   │            │             │
┌──▼──────┐ ┌──▼──────┐ ┌────▼────────┐
│ Docling │ │   LLM   │ │Normalisation│
│ workers │ │ workers │ │   service   │
│  (CPU)  │ │(GPU/API)│ │             │
└─────────┘ └─────────┘ └─────────────┘
```

---

## API layer (FastAPI)

FastAPI is the natural choice: async by default, native Pydantic integration (same models used internally), and automatic OpenAPI docs.

**Image submission flow**

Product label images can be large. The API never handles binary uploads directly — doing so ties up application workers, hits request size limits, and creates unnecessary latency. Instead, image submission uses pre-signed S3 URLs. From the end user's perspective this is a single action ("upload image"); the client-side code handles the flow transparently:

1. Client code calls `POST /images/upload-url` → receives a short-lived pre-signed S3 PUT URL
2. Client code uploads the image file directly to S3 using that URL (API not involved)
3. Client code calls `POST /images` with the S3 object key → job is queued, `job_id` returned
4. Workers fetch the image from S3 at processing time

This keeps binary data out of the application layer entirely, decouples upload speed from processing capacity, and the image remains in durable storage for reprocessing or audit.

**Endpoints:**

| Method | Path | Description |
|---|---|---|
| `POST` | `/images/upload-url` | Request a pre-signed S3 PUT URL for a given filename |
| `POST` | `/images` | Submit one or more S3 object keys for processing |
| `GET` | `/images/{job_id}` | Poll job status and retrieve results |
| `GET` | `/nutrients` | Query extracted dataset with filters |
| `GET` | `/synonyms` | Browse normalisation knowledge base |
| `POST` | `/synonyms/{id}/approve` | Human review: promote pending entry |
| `POST` | `/synonyms/{id}/reject` | Human review: reject pending entry |

**Middleware stack:**

- **Authentication** — API key via `Authorization` header. Keys are scoped: read-only, write, admin (synonym approval). No OAuth for an internal service; API keys are simpler, auditable, and revocable.
- **Rate limiting** — per API key, enforced at the middleware level before any business logic runs. Prevents runaway clients from exhausting LLM quota or flooding the queue.
- **Request validation** — S3 key format, maximum batch size per request. Image format and size validation happens at the worker level after fetch, not at the API boundary (the API never sees the file).
- **Request logging** — structured JSON logs per request: key ID, endpoint, latency, status. Fed to whatever observability stack is in use.
- **CORS** — locked to known origins. Not open by default.

---

## Task queue (Celery + Redis)

Image processing is not a request-response operation. A batch of 1000 images cannot block an HTTP connection. Celery with Redis as the broker handles this.

**Task types:**

| Task | Description | Scaling unit |
|---|---|---|
| `process_image` | Full pipeline for a single image | CPU (Docling) + GPU/API (LLM) |
| `run_normalisation_batch` | Batch LLM job for unknowns queue | API only, run on schedule |
| `update_frequencies` | Recount and reorder the synonym KB | DB-bound, lightweight |
| `trigger_finetune_check` | Evaluate if new labelled data warrants fine-tuning | Scheduled, low frequency |

The Docling step and the LLM extraction step have different resource profiles and should run in separate worker pools:

- **Docling workers**: CPU-bound, no GPU required, horizontally scalable. Scale these when image throughput is the bottleneck.
- **LLM workers**: bound by GPU availability (local) or API rate limits (cloud). Scale independently. If using a local model, each worker needs GPU access; if cloud, concurrency is a function of rate limits and budget.

Separating these allows scaling each bottleneck independently without over-provisioning everything.

---

## Storage

### PostgreSQL (primary store)

All persistent data lives in PostgreSQL. No separate services for things that fit in a relational database.

**Core tables:**

`jobs` — processing job state (pending, running, failed, complete), timestamps, source image path or hash.

`extractions` — one row per extracted nutrient per image. The full output schema from the pipeline including `extraction_path` and `confidence`.

`synonyms` — the normalisation knowledge base. Schema:

```sql
CREATE TABLE synonyms (
    id          UUID PRIMARY KEY,
    raw_name    TEXT NOT NULL,
    standard    TEXT NOT NULL,          -- INFOODS Tagname or equivalent
    source      TEXT NOT NULL,          -- 'infoods' | 'usda' | 'llm_generated' | 'manual'
    status      TEXT NOT NULL,          -- 'verified' | 'pending_review' | 'rejected'
    frequency   INTEGER DEFAULT 0,      -- count across all processed images
    added_at    TIMESTAMPTZ NOT NULL,
    reviewed_by TEXT,
    reviewed_at TIMESTAMPTZ
);

CREATE INDEX ON synonyms (lower(raw_name));          -- primary lookup path
CREATE INDEX ON synonyms (standard);                 -- reverse lookup
CREATE INDEX ON synonyms (status, frequency DESC);   -- review queue ordered by impact
```

`fingerprints` — nutritional vectors per product. Two representations: `nutrients jsonb` (sparse human-readable map, per-100g) and `embedding vector` (dense fixed-length, for similarity search). See below.

### Fingerprint storage and similarity search

The nutritional fingerprint has two distinct use cases with different storage requirements:

**Offline batch use cases** (product type clustering, extraction validation, periodic cross-referencing with USDA FoodData Central) do not require real-time vector search. The sparse `jsonb` representation in PostgreSQL is sufficient — these jobs run as scheduled Celery tasks and scan the table.

**Online use cases** (near-duplicate detection at ingestion time — checking whether an incoming product is essentially the same as one already processed) do benefit from fast similarity search. Without it, deduplication at scale would require a full table scan on every submission.

For the online case, `pgvector` as a PostgreSQL extension is the right choice at this scale: it avoids introducing a separate vector database service, keeps similarity search co-located with the rest of the data, and handles tens of millions of vectors comfortably. A dedicated vector store (Qdrant, Weaviate) would be worth considering only if similarity search became the dominant query pattern or the fingerprint dimensionality grew significantly.

```sql
CREATE EXTENSION vector;

CREATE TABLE fingerprints (
    id          UUID PRIMARY KEY,
    job_id      UUID REFERENCES jobs(id),
    nutrients   JSONB NOT NULL,                   -- sparse map, per-100g, human-readable
    embedding   vector(256),                      -- dense representation for ANN search
    created_at  TIMESTAMPTZ NOT NULL
);

CREATE INDEX ON fingerprints USING ivfflat (embedding vector_cosine_ops);
```

The dense embedding is derived from the sparse nutrient map by projecting onto a fixed canonical nutrient list (ordered by INFOODS Tagname), zero-filling missing nutrients, and normalising to unit length.

### Redis (cache + broker)

Redis serves two roles:

**Broker** — Celery task queue. Standard configuration.

**Cache** — two hot paths benefit from caching:

- **Image hash → extraction result.** Before submitting an image for processing, hash it (SHA-256). If the hash exists in Redis, return the cached result immediately. Avoids reprocessing the same image submitted multiple times.
- **Normalisation lookups.** The most frequent raw nutrient names (top N by frequency) are cached in Redis. The synonym table reordering job keeps this cache warm. A lookup that hits the DB instead of Redis is not a failure, just slower.

TTL on extraction cache: long (days to weeks). The underlying image is not changing. TTL on normalisation cache: shorter (hours), since the synonym KB is updated periodically.

---

## Scaling considerations

The pipeline stages have independent resource profiles. Containerising each stage separately (Docker Compose for development, Kubernetes for production) allows targeted scaling:

| Stage | Resource profile | Scale trigger |
|---|---|---|
| FastAPI | Lightweight, IO-bound | Request rate |
| Docling workers | CPU-heavy, memory-moderate | Image queue depth |
| LLM workers (local) | GPU-bound | Image queue depth + GPU availability |
| LLM workers (cloud) | API rate-bound | Queue depth + spend budget |
| Normalisation service | DB-bound, lightweight | Unknowns queue depth |
| PostgreSQL | IO-bound at scale | Read replicas for query load |

For the common case — a team processing tens of thousands of images per day — a single machine with a few Docling workers and connection pooling to PostgreSQL is sufficient. The architecture does not require Kubernetes to be operational; it scales into it if needed.

---

## What is not here

**Message broker beyond Celery/Redis.** Kafka or RabbitMQ would be appropriate if the pipeline had multiple independent consumers of the same events, or required guaranteed delivery with replay. For this use case, Redis as a Celery broker is sufficient and avoids an additional service.

**Separate search service (Elasticsearch).** The normalisation lookup is a simple exact/fuzzy match against a bounded dataset. PostgreSQL with `pg_trgm` (trigram indexing) handles fuzzy matching without an additional service. Elasticsearch would be worth it if the synonym KB grew to millions of entries or required full-text ranking — neither applies here.

**CDN in front of S3.** For a read-heavy use case where clients frequently retrieve the same label images, a CDN layer over S3 reduces latency and egress cost. Not relevant for a write-heavy ingestion pipeline.
