PROMPT_TABLE = """Extract ALL nutrients from the structured nutrition table below.

For each row capture:
- name: exact text as printed on the label
- value: exact value token as printed (e.g. "<5", "trace", "0.9"); use null if absent
- unit: g, mg, µg, mcg, kcal, kJ, %DV, %NRV, IU, etc.
- per_serving: amount per serving if present
- per_100g: amount per 100g/ml if present

Include sub-rows (e.g. "of which saturates") as individual entries.
Capture the product name if visible anywhere.
If no nutritional data is present, return an empty nutrients list.

Return only the JSON object matching the schema. No explanations.

--- TEXT ---
{text}
"""

PROMPT_PARAGRAPH = """Extract ALL nutritional information from this product label text.

For each nutrient capture:
- name: exact text as printed on the label
- value: exact value token as printed (e.g. "<5", "trace", "0.9"); use null if absent given
- unit: g, mg, µg, mcg, kcal, kJ, %DV, %NRV, IU, etc.
- per_serving: amount per serving if identifiable
- per_100g: amount per 100g/ml if identifiable

If no nutritional data with quantities is present, return an empty nutrients list.
Capture the product name if visible.

Return only the JSON object matching the schema. No explanations.

--- TEXT ---
{text}
"""

PROMPT_MIXED = """Extract ALL nutrients from this product label content.

The content has two clearly labelled sections:
- "## NUTRITION TABLES": structured data — use as primary source
- "## LABEL TEXT": free text — supplement with anything not already in the tables

For each nutrient capture:
- name: exact text as printed on the label
- value: numeric value as a string; convert "<0.1" to "0.1"; use null if absent
- unit: g, mg, µg, mcg, kcal, kJ, %DV, %NRV, IU, etc.
- per_serving: amount per serving if present
- per_100g: amount per 100g/ml if present

Do not duplicate entries already captured from the tables.
Capture the product name if visible.

Return only the JSON object matching the schema. No explanations.

--- CONTENT ---
{text}
"""
