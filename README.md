# Nutrition Label Parser — Design & Problem Analysis

This document describes the reasoning behind the system: what problems were identified, why they are hard, what approaches were considered, and what tradeoffs were made.

There are three companion documents:
- [TECHNICAL.md](./TECHNICAL.md) — pipeline internals, stack choices, and fine-tuning roadmap
- [ARCHITECTURE.md](./ARCHITECTURE.md) — how a production-grade system would be built: API, storage, task queue, scaling
- [IMPLEMENTATION.md](./IMPLEMENTATION.md) — what is actually implemented and running here

The distinction between ARCHITECTURE.md and IMPLEMENTATION.md is intentional. A take-home assignment is not a production system, and presenting one as the other would be dishonest. What is documented in ARCHITECTURE.md reflects how this would be built given real operational requirements; what is in IMPLEMENTATION.md is what was built given the time and scope of this exercise.

---

## 1. The Problem

Consumer product labels encode nutritional information in images. Extracting that information into a structured dataset sounds straightforward — read the label, write a row. In practice, the problem has at least five distinct layers of difficulty that compound each other.

The sample images provided illustrate this well: some have structured FDA-style nutrition facts panels, others have European NRV-format tables, others have no table at all and embed nutritional information in dense ingredient paragraphs, and several use inverted colour schemes (white text on black) that are hostile to standard OCR. And this is 13 images. At millions of images, every edge case becomes a category.

The design choices documented here were made with that scale in mind.

---

## 2. Challenges

### 2.1 OCR on non-standard documents

Standard OCR tooling — and most document understanding models — is trained predominantly on business documents: PDFs, scanned reports, research papers. Product labels are structurally different in ways that matter:

- **Inverted colour schemes.** White text on dark or black backgrounds is common in supplement and nootropic labels. Binarisation algorithms optimised for dark-on-white fail or produce noise. Several images in the sample dataset use this scheme. The decision here is deliberate: aggressive contrast normalisation as a preprocessing step is not applied by default, because it can destroy fine print detail and compound errors with downstream models that perform their own preprocessing. The appropriate response is a document understanding model that handles this natively, with contrast adjustment as a targeted fallback only when the primary path fails.

- **Compressed and decorative typography.** Labels use brand fonts, condensed weights, and small point sizes that differ significantly from the document fonts in most training corpora. This is largely a function of the model's training distribution and is best addressed through domain-specific fine-tuning rather than image preprocessing — discussed in the technical document.

- **Rotated and skewed content.** Products are not always photographed perfectly aligned. For non-right-angle skew, a projection profile approach works well: binarise the image, then for each candidate angle measure the variance of horizontal pixel projections. The angle that maximises row variance — where pixels align into clean horizontal bands of text — is the correct orientation. This technique has a hard constraint: it assumes the image is planar. It does not handle perspective distortion or curved surfaces (a product on a cylindrical container, a photograph taken at an angle). That boundary is documented, not glossed over.

- **Mixed content types on the same image.** A single label may contain a structured nutrition table, a paragraph of ingredient text, marketing copy, and regulatory boilerplate — each requiring different handling. This is not strictly an OCR problem; it is a layout understanding problem. The document understanding step classifies regions by type. How those regions are then routed is covered in section 2.3.

### 2.2 Multilingual labels

A recent study evaluating GPT-4V, GPT-4o, and Gemini on bilingual food product labels (English and Arabic) quantifies the severity of this problem [1]. GPT-4o achieves a Jaccard Index of 99.4% on English element extraction. On Arabic, without post-processing, the same model achieves 19.2%. With a post-processing pipeline, Arabic accuracy recovers to 98.4%.

The takeaway is not that Arabic is a special case. It is that any language that diverges from the training distribution of a vision model — through script, numeral system, or label convention — can degrade dramatically. The same effect will appear with Chinese, Hebrew, Cyrillic, and other scripts. Assuming English-language performance generalises to all inputs is a category error.

The correct architectural response has two layers. First, language detection before extraction, so that the technology used can be selected or configured based on the detected script. Second, for languages where available models still underperform, fine-tuning on domain-specific examples — nutrition labels in that language — is the appropriate solution. This requires annotated training data, which the pipeline itself can generate over time: human corrections to low-confidence extractions become labelled examples. The specific tooling choices for language-aware extraction are covered in the technical document.

### 2.3 Unstructured content and the classification problem

Not every product label image contains a structured nutrition facts panel. Based on observation of the sample dataset provided, a significant portion of images contain only ingredient lists in prose form, or are marketing shots with no quantified nutritional data at all. This proportion cannot be reliably generalised beyond this dataset — at scale it will vary by product category, region, and source — but the architectural implication holds regardless of the exact proportion. Sending all images through the same extraction prompt produces hallucinated structure where none exists — a well-documented failure mode of generative models when asked to extract from images with no extractable content.

The classification decision should not be made on the raw image, which would require an additional model call. It should be made on the output of the document understanding step. If that step extracts a table, the image contains structured data. If it extracts only paragraphs, the image contains unstructured text at best. If it extracts almost nothing, the image should be skipped.

This yields three extraction paths:

- **Table path.** The structured table is passed to an LLM with a prompt optimised for precise extraction from tabular data. Confidence in the output is high.
- **Paragraph path.** The extracted text is passed to an LLM with a prompt that acknowledges the unstructured nature of the input and instructs best-effort extraction. Confidence in the output is explicitly lower, and this is recorded per row in the output.
- **Mixed path.** Many labels contain both a nutrition facts table and ingredient or supplement paragraphs. These are not the same content: the table captures structured macros and micronutrients with amounts, while the paragraph may list additional compounds, excipients, or co-factors not represented in the table. Both should be extracted independently using their respective prompts, then merged. Where a nutrient appears in both, the table-extracted value takes precedence. Nutrients present only in the paragraph are added with lower confidence.

The classification is free — the document understanding step has already run. And it is transparent: every output row records which path produced it.

### 2.4 Normalisation at scale

Labels use inconsistent names for the same nutrients. "Ascorbic Acid", "Vitamin C", and "L-Ascorbate" all refer to the same thing. "Cholecalciferol" and "Vitamin D3" are the same. "Pyridoxine HCl", "Pyridoxine Hydrochloride", and "Vitamin B6" are the same. The number of known synonyms for all nutritional compounds runs into the tens of thousands.

**Why not an LLM for normalisation?**

At 13 images, asking the LLM to normalise each raw name during extraction is convenient. At millions of images with hundreds of thousands of distinct ingredient strings, it is not viable — too slow, too expensive, and the synonym space is too large to embed in a prompt.

**Why not semantic similarity search?**

Nutrient names are chemical and pharmaceutical terms. General-purpose sentence embeddings are not trained on biochemical nomenclature. "Cholecalciferol" and "Vitamin D3" share no lexical surface similarity and will score poorly under cosine similarity in a generic embedding space. A biomedical embedding model (BioBERT, PubMedBERT) would partially address this, but at significant added complexity and still without guarantees on proprietary branded ingredient names.

**The approach: a growing knowledge base**

The canonical reference for nutrient names is INFOODS (FAO/WHO nutrient Tagnames) — the most widely used international standard. Normalisation starts with exact and fuzzy matching (Levenshtein distance) against this reference.

Raw names that do not match enter an unknowns queue. Periodically, a batch LLM job processes the queue: "for each of these terms, list all known synonyms and aliases." This is one LLM call per batch, not one per nutrient. Generated synonyms enter the knowledge base with a `pending_review` status and are promoted to active by a human reviewer. Frequency counts across all processed images reorder the lookup for performance.

The knowledge base is versioned. Every entry carries a timestamp, source, and confidence status. It grows with the pipeline, and the proportion of unknowns decreases over time. The LLM is used once, offline, to enrich a deterministic system — not inline on every document.

**Unit normalisation: more layers than it appears**

Surface-level unit harmonisation is simple: "milligrams", "mg", "mgs" all map to `mg`. That layer is handled deterministically. Below it are several harder problems.

**Reference basis: per serving vs. per 100g.** US labels report values per serving size. EU labels typically report per 100g or 100ml, often alongside a per-serving column. These are not interchangeable without knowing the serving size. The pipeline captures both where present and records the reference basis explicitly. Downstream consumers decide which to use; the pipeline does not silently pick one.

**%DV vs. %NRV.** US labels express micronutrient adequacy as a percentage of the Daily Value (FDA reference). EU labels use Nutrient Reference Values (NRV), defined under EC 1169/2011. The reference amounts differ between the two standards for several nutrients. A single `daily_value_pct` column that conflates %DV and %NRV is misleading. The output schema records the regulatory framework alongside the percentage where it can be inferred from label format or country of origin.

**IU (International Units).** One IU of Vitamin A is not the same mass as one IU of Vitamin D. The conversion factor from IU to µg is substance-dependent and in some cases further depends on the specific chemical form (retinol vs. beta-carotene for Vitamin A; D2 vs. D3 for Vitamin D). Converting IU silently using a generic factor produces wrong numbers. The pipeline preserves IU as-is and flags it for downstream handling where the nutrient identity is known.

**Biochemical equivalency units.** Some nutrients are reported in units that already encode a bioactivity equivalence: mg NE (niacin equivalents), µg RAE (retinol activity equivalents), mg ATE (alpha-tocopherol equivalents). These are not simple mass units — they represent converted values that account for metabolic efficiency of different compound forms. Treating them as plain mass units produces comparisons that are numerically inconsistent. They are extracted and stored with their full unit string intact rather than stripped to a base unit.

**Non-numeric values.** Labels use "trace", "<1", "0\*", and similar expressions where a numeric value is not meaningful or not required by regulation. These are extracted as-is into a separate `amount_raw` field, with `amount` left null, rather than coerced to zero or discarded.

### 2.5 Regulatory and geographic variation

International reference databases for nutrients — INFOODS, USDA FoodData Central, Open Food Facts — are not neutral. They reflect the regulatory environments and food cultures of the countries and institutions that produced them.

This has concrete implications:

**Mandatory fortification.** In the United States, flour is required by law to be enriched with niacin, iron, thiamine, riboflavin, and folic acid. These nutrients will appear on US product labels as a matter of regulation, not formulation. The same product manufactured in a country without that regulation will show none of them. A normalisation database built primarily on US data will be biased toward these nutrients and may lack entries for additives common elsewhere.

**Permitted additives vary by jurisdiction.** Preservatives, antioxidants, and stabilisers approved in one regulatory framework may be prohibited or simply absent in another. Ingredients that appear frequently on labels from one region may have no entry in international databases because they are not consumed — or not labelled — at volume elsewhere.

**Ingredients that do not cross cultures.** Some nutritional compounds are specific to particular food traditions and are effectively absent from international databases. A normalisation system that assumes completeness of its reference data will silently produce unknowns for these terms rather than flagging a coverage gap.

The practical implication is that the normalisation knowledge base cannot be treated as a solved problem by pointing to an existing database. Geographic and regulatory metadata — country of manufacture, target market, applicable food standard — should be captured alongside the nutritional data where available, and the knowledge base should be understood as having explicit coverage boundaries that expand with use.

### 2.6 Evaluation without ground truth

Evaluating extraction quality without labelled ground truth requires proxy signals. The study cited above uses Jaccard Index between predicted and annotated nutritional elements as the primary metric [1] — a reasonable choice that measures set overlap between extracted and reference nutrients.

Without a labelled dataset, the following proxy signals are available:

- **Document understanding signal.** Did the OCR step find a table, only paragraphs, or nothing? Each outcome carries a prior on extraction quality.
- **LLM confidence.** The extraction prompt includes a confidence field (`high / medium / low`) in the Pydantic output model. Low-confidence extractions are routed to human review.
- **Statistical anomaly detection.** Extracted values outside physiologically plausible ranges (protein > 100g per serving, Vitamin C > 10,000mg) are flagged automatically.
- **Completeness heuristic.** If the document understanding step found "Supplement Facts" in the text but the LLM returned fewer than three nutrients, something likely failed.
- **Human spot-check.** A random 1–2% sample, reviewed periodically, provides calibration against model drift.

The Zenodo dataset released alongside [1] — 294 manually annotated bilingual food label images — provides a starting point for benchmarking against a labelled reference.

---

## 3. The Nutritional Fingerprint

After extraction, each product has a sparse vector of normalised nutrients indexed by canonical name and normalised to per-100g. That vector is a product fingerprint.

The concept is analogous to browser fingerprinting in web security. A browser does not need to set a cookie to be identified: the combination of browser version, installed fonts, screen resolution, timezone offset, and hardware features creates a signature unique enough to track users across sessions. No single signal is sufficient; the combination is. Similarly, no single nutrient value identifies a product type — but the combination of protein, fat, carbohydrate, vitamin, and mineral profile creates a signature that is often distinctive.

This fingerprint has several uses:

**Product type classification.** Vectors of protein powders cluster together. Multivitamins cluster together. Omega-3 supplements cluster together. These clusters emerge from the data without predefined labels and can feed back into the pipeline: knowing the product type improves prompt selection and normalisaton heuristics.

**Near-duplicate detection.** If two images produce nearly identical fingerprints, they likely represent the same product or a close variant. At scale this is a deduplication signal.

**Extraction validation.** A product whose label reads "High Protein Bar" but whose fingerprint contains 0g of protein indicates an extraction failure. The fingerprint is a sanity check on the output.

**Cross-referencing with external databases.** USDA FoodData Central and Open Food Facts both expose nutritional profiles in the same vector space. Nearest-neighbour matching against these databases provides an independent validation signal and a potential source of enrichment for incomplete extractions.

**Known limitation: branded vs. white label products.** Two products with identical formulas — a branded product and its white-label equivalent — will produce identical nutritional fingerprints. The fingerprint cannot distinguish them by composition alone. This is where textual signals extracted from the same label become relevant: brand name, product name, marketing claims ("High Protein", "Sugar Free", "Clinically Dosed"), and manufacturer information are all present on most labels and extractable by the same document understanding step. These signals do not form a fingerprint in the same sense — they are not stable across reformulations — but combined with the nutritional vector they provide enough signal to distinguish otherwise identical compositions. The fingerprint is one layer in a broader product identity system, not a complete solution on its own.

---

## 4. What was not built, and why

**YOLO / object detection pre-step.** The sample images are already cropped close to the label area. A region detection model would add value if images arrived as raw product photos where the label occupies a small portion of the frame. The architecture supports inserting this step before document understanding. It is the right addition when input quality cannot be controlled — not needed for the current dataset.

**End-to-end Vision LLM pipeline.** Sending images directly to a vision model for extraction works at small scale. It was rejected as a primary approach for three reasons: external API dependency makes the pipeline fragile; cost scales linearly with image volume; and the model has no structural guarantees — it may hallucinate table structure where none exists. A Vision LLM remains a valid fallback for images that the document understanding step cannot parse.

**Semantic similarity for normalisation.** Intuitive, but the wrong tool for biochemical nomenclature. Documented in section 2.4.

---

## 5. References

[1] Alotaibi, M. et al. (2025). *Automated Extraction of Nutritional Information from Bilingual Food Product Labels Using Large Language Models*. PMC12387780. https://pmc.ncbi.nlm.nih.gov/articles/PMC12387780/
