# What is actually implemented

This take-home delivers a working pipeline, not a production system. The design documents ([README.md](./README.md), [TECHNICAL.md](./TECHNICAL.md), [ARCHITECTURE.md](./ARCHITECTURE.md)) describe the full problem space and how a production-grade system would be built. This document describes what is actually running here.

---

## Stack

- **Docling** — local document understanding, table detection, OCR
- **FastAPI** — single endpoint to submit an image and retrieve results
- **LLM** — configurable: Anthropic, OpenAI, or local via Ollama (`qwen2.5vl:7b`)
- **Docker Compose** — three services: `qwen` (Ollama), `api` (FastAPI), `runner` (batch processor)

No database. No queue. No Redis. Results are returned synchronously and written to `output/`.

---

## Running it

```bash
# Local LLM (no API key needed) — starts Ollama, API, and runs all sample images
docker compose up

# Cloud provider instead of local LLM
LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=... docker compose up api
```

The `runner` service starts automatically once the API is healthy and sends every image in `Sample_images/` through the pipeline. Results land in `output/` as individual CSV files.

To process images manually against a running API:

```bash
# Single image
curl -X POST http://localhost:8000/v1/process \
  -F "file=@Sample_images/product_01.png"

# All sample images at once (via the runner command)
KENSAI_API_URL=http://localhost:8000/v1/process \
KENSAI_IMAGES_DIR=./Sample_images \
kensai-run-samples
```

---

## Project structure

```
source_code/src/kensai/
├── app.py                          # FastAPI app + lifespan
├── core/
│   ├── config.py                   # pydantic-settings (env vars)
│   └── initialize.py               # service singletons, FastAPI dependency
├── endpoints/v1/process.py         # POST /v1/process
├── services/extractor/
│   ├── service.py                  # LabelExtractor — pipeline orchestrator
│   ├── text_extractor/             # Docling wrapper → DoclingOutput
│   ├── data_extractor/             # LLM extraction → ExtractionResult
│   └── normaliser/                 # static lookup → INFOODS canonical names
├── schemas/extraction/             # DoclingOutput, ExtractionResult, ProcessResponse
├── libraries/llm/                  # provider abstraction (Anthropic, OpenAI, Qwen)
└── commands/run_samples.py         # batch runner (kensai-run-samples)
```

---

## Pipeline (per image)

1. **Docling** — converts the image using Tesseract CLI OCR at 2× scale; extracts tables (as Markdown) and paragraphs (as plain text)
2. **Classification** — `DoclingOutput.data_type` classifies the content as `TABLE`, `PARAGRAPH`, `MIXED`, or `EMPTY`
3. **LLM extraction** — selects the appropriate prompt template and calls the configured provider for a structured `ExtractionResult`
4. **Normalisation** — maps nutrient names to INFOODS Tagnames via a static lookup; unknown terms pass through unchanged
5. **Output** — CSV written to `output/<filename>.csv`; `ProcessResponse` returned in the API response

---

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `qwen` | `anthropic` / `openai` / `qwen` |
| `ANTHROPIC_API_KEY` | — | Required if provider is `anthropic` |
| `OPENAI_API_KEY` | — | Required if provider is `openai` |
| `QWEN_BASE_URL` | `http://qwen:11434/v1` | Ollama endpoint |
| `QWEN_MODEL` | `qwen2.5vl:7b` | Ollama model tag |
| `OUTPUT_DIR` | `/app/output` | Where CSVs are written |

---

## Tests

I haven't implemented tests because of lack of time. Instead, I wrote some files including a description of
what I would test.

---

## What is not implemented

Everything in [ARCHITECTURE.md](./ARCHITECTURE.md): S3 image handling, Celery task queue, PostgreSQL, Redis cache, pgvector fingerprints, authentication, rate limiting, the normalisation knowledge base with human review.

The normalisation step is a static lookup covering the most common nutrients (~120 synonyms). Unknown terms pass through as-is rather than falling back to the LLM — keeping the step fast and deterministic.

The pipeline runs synchronously per image. At the scale described in the design documents this would not hold.

