# Technical Architecture

This document covers implementation choices, pipeline structure, scalability considerations, and the roadmap for model improvement. For the problem analysis and design rationale, see [README.md](./README.md).

---

## Stack

| Component | Choice | Rationale |
|---|---|---|
| Document understanding | Docling | Local rule-based + ML pipeline (not an LLM): layout analysis via DocLayNet, table detection, OCR — runs entirely on-device |
| OCR backend (default) | Tesseract CLI (via Docling) | Reliable printed-text OCR, ships as a system package, no external API |
| LLM extraction | Configurable — see below | Structured output via Pydantic, provider-agnostic |
| Data validation | Pydantic v2 | Typed extraction schema with confidence field |
| Package management | uv | Fast, reproducible environments |
| Language | Python 3.12 | |

### LLM provider configuration

The extraction step is provider-agnostic. Three backends are supported, selectable via environment variable:

| Provider | Model | When to use |
|---|---|---|
| Anthropic | claude-sonnet-4-6 | Best quality, requires API key |
| OpenAI | gpt-4o | Alternative cloud option, requires API key |
| Ollama (local) | qwen2.5vl:7b | Zero cost, fully local, no API key needed |

The local Ollama path is the default for development and the recommended option for running the pipeline without external dependencies. `qwen2.5vl:7b` provides vision capabilities in a model small enough to run on a consumer GPU or CPU. For production at scale, a cloud provider with batching is more practical.

```bash
# Local (default)
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5vl:7b

# Cloud
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-6
LLM_API_KEY=...
```

---

## Pipeline

```
Image
  │
  ├─ [Optional] Preprocessing
  │     Skew detection via projection profiles (OpenCV)
  │     Applied only if skew angle > threshold
  │
  ├─ Language detection
  │     Metadata or first-pass OCR signal
  │     Selects appropriate Docling OCR backend
  │
  ├─ Docling
  │     Layout analysis (DocLayNet)
  │     Table extraction → structured data
  │     Paragraph extraction → raw text
  │
  ├─ Content classification
  │     Rule-based on Docling output:
  │       table found            → extraction path A
  │       table + paragraphs     → extraction path C (mixed)
  │       paragraphs only        → extraction path B
  │       nothing / low quality  → Vision LLM fallback
  │       nothing + no fallback  → skip
  │
  ├─ LLM extraction (Pydantic)
  │     Path A: structured table extraction prompt
  │     Path B: best-effort unstructured extraction prompt
  │     Path C: both prompts independently → merge (table takes precedence)
  │     Output fields: nutrient_name_raw, amount, unit,
  │                    per_serving, daily_value_pct, confidence,
  │                    extraction_path
  │
  ├─ [Fallback] Vision LLM
  │     Triggered when Docling returns nothing or low-confidence output
  │     Image sent directly to the configured LLM provider
  │     Same Pydantic output schema, confidence capped at medium
  │     Note: qwen2.5vl:7b supports vision natively — local fallback
  │     requires no additional provider or API key
  │
  ├─ Normalisation lookup
  │     Exact match → canonical INFOODS name
  │     Fuzzy match (Levenshtein) → canonical name
  │     No match → unknowns queue
  │
  └─ CSV output
        output/nutrition_data.csv
```

---

## Output schema

| Column | Description |
|---|---|
| `product_image` | Source filename |
| `nutrient_name_raw` | Exact text as it appears on the label |
| `nutrient_name_standard` | Canonical INFOODS identifier |
| `amount` | Numeric value |
| `unit` | Normalised unit: g, mg, µg, IU |
| `per_serving` | Amount per stated serving size |
| `daily_value_pct` | % Daily Value / NRV if present on label |
| `extraction_path` | `table` or `paragraph` |
| `confidence` | `high / medium / low` — LLM self-reported |

The schema extends the base columns specified in the brief. `extraction_path` and `confidence` are added to support downstream filtering and quality monitoring.

---

## Normalisation knowledge base

The lookup dictionary is built from INFOODS FAO/WHO Tagnames as the canonical reference. It is a versioned artifact — not a config file — with the following entry structure:

```json
{
  "ascorbic acid": {
    "standard": "vitamin_c",
    "source": "infoods",
    "confidence": "verified",
    "added": "2025-01-01",
    "frequency": 1482
  }
}
```

**Unknowns pipeline (offline, batch):**

1. Raw names with no match accumulate in the unknowns queue
2. Periodic batch job: single LLM call with all queued unknowns → returns synonyms and canonical mappings
3. New entries added with `confidence: pending_review`
4. Human reviewer promotes or rejects
5. Frequency counts are updated on each pipeline run and used to reorder the lookup (most common terms first)

---

## Scalability

The pipeline is stateless per image. Horizontal scaling is straightforward — multiple workers process images concurrently, writing to a shared output store. The normalisation lookup is read-only at inference time and can be cached in memory.

The main bottleneck at scale is the LLM extraction step. Mitigation options:

- Batch requests where the model API supports it
- Local model (e.g. Llama 3 Vision, Qwen-VL) for cost reduction at high volume
- Cache extraction results by image hash to avoid reprocessing identical or near-identical images

The nutritional fingerprint enables deduplication before processing: if an incoming image's fingerprint closely matches an existing record, it can be flagged for review rather than processed again.

---

## On agentic orchestration and MCP

The current landscape of AI tooling trends toward wrapping everything in agentic frameworks — pipelines where an LLM dynamically decides what step to execute next, often exposed via MCP (Model Context Protocol) or similar orchestration layers.

This pipeline deliberately does not use that approach, and the reason is worth stating explicitly.

MCP and agentic orchestration solve a real problem: **interactive, open-ended tasks** where the sequence of actions cannot be determined in advance. A conversational assistant that needs to decide whether to query a database, call an API, or ask a clarifying question is a natural fit. The LLM's ability to reason about what to do next is the point.

This pipeline is the opposite: a **batch process with a fixed, predictable sequence**. Every image goes through the same steps in the same order. The decision of which extraction prompt to use is a three-way branch on Docling's output — a condition that does not require a language model to evaluate. Routing that decision through an LLM agent would add latency, cost, and a non-deterministic step to what is fundamentally a rule.

At the scale this system is designed for — millions of images — those properties matter:

- **Deterministic orchestration** means a failure at step N can be retried from step N without re-running the pipeline from scratch
- **Predictable cost** means the LLM is called exactly once per image, not a variable number of times depending on what an agent decides
- **Explicit control flow** means the system is debuggable: you can inspect the output of each step independently

Where agentic orchestration with MCP would be the right choice is in a different product: an interactive query interface over the already-generated dataset, where a user asks "find me all high-protein products under 5g sugar" and an agent decides whether to query the database, apply filters, or request clarification. That is a valid and natural extension — but it is a layer built on top of this pipeline, not a replacement for it.

---

## Fine-tuning roadmap

Two components are candidates for domain-specific fine-tuning as labelled data accumulates:

**1. Docling layout model (DocLayNet)**

DocLayNet was trained on business documents. Nutrition labels differ in colour scheme, typography, and table structure. Fine-tuning on annotated label images — with bounding boxes marking table regions, paragraph regions, and non-nutritional content — would improve table detection accuracy on dark-background and non-standard layouts.

Starting point: the Zenodo dataset from [1] provides 294 annotated bilingual food label images. Human review outputs from the production pipeline provide additional training data over time.

**2. OCR backend (language-specific)**

Tesseract supports 100+ languages via language packs. For languages where extraction quality is demonstrably low — Arabic, Chinese, Hebrew — swapping in the appropriate Tesseract language model is the targeted fix, or fine-tuning on domain-specific examples (nutrition labels in that language with ground-truth transcriptions). The production pipeline generates these examples: human corrections to low-confidence extractions are training data.

Fine-tuning is not a first step. It requires labelled data, and that data comes from running the base pipeline and reviewing its outputs. The architecture is designed to generate its own training data as a byproduct of normal operation.

---

## References

[1] Alotaibi, M. et al. (2025). *Automated Extraction of Nutritional Information from Bilingual Food Product Labels Using Large Language Models*. PMC12387780. https://pmc.ncbi.nlm.nih.gov/articles/PMC12387780/
