PROMPT_TABLE = """Extract ALL nutrients from the structured nutrition table below.

  A table may contain information regarding the number of servings per package and the weight
  of a serving. Use this information to calculate the amount of each nutrient in the package.

  Every row of the table may contain information regarding a different nutrient. If so, for each 
  nutrient, capture: 
  - name: exact text as printed on the label. Avoid using any units in the name.
  - per_serving: amount per serving if present. Don't extract the unit from this field.
  - per_100g: amount per 100g/ml if present. Don't extract the unit from this field.
  - percentage_of_daily_value: percentage of daily value if present (%DV, %NRV, ...). 
    If not present, use null.
  - value: exact value token as printed (e.g. "<5", "trace", "0.9"). NOTE: In tables this value
  might be found under the per_serving or per_100g fields. In such cases, we need the total amount
  of the nutrient in the package, which will require to multiply the per_serving per the number of 
  servings in the package. If we use the per_100g field, we need to multiply it by the weight of a serving
  too. Otherwise, use null.
  - unit: g, mg, µg, mcg, kcal, kJ, IU, etc. Cannot be percentage (%).

  Include sub-rows (e.g. "of which saturates") as individual entries.
  Capture the product name if visible anywhere.
  If no nutritional data is present, return an empty nutrients list.

  Return only the JSON object matching the schema. No explanations.
  Return only one entry per nutrient name repeated.
  In such cases, use an entry that don't contain the value "IU" as its unit if possible.
"""

PROMPT_PARAGRAPH = """Extract ALL nutritional information from this product label text.

For each nutrient capture:
- name: exact text as printed on the label. Avoid using any units in the name.
- value: exact value token as printed (e.g. "<5", "trace", "0.9"); use null if absent given
- unit: g, mg, µg, mcg, kcal, kJ, IU, etc. Cannot be percentage (%).
- per_serving: amount per serving if identifiable. Don't extract the unit from this field.
- per_100g: amount per 100g/ml if identifiable. Don't extract the unit from this field.
- percentage_of_daily_value: percentage of daily value if present (%DV, %NRV, ...). Use null if absent.

If no nutritional data with quantities is present, return an empty nutrients list.
Capture the product name if visible.

Return only the JSON object matching the schema. No explanations. Return only one entry per nutrient name
repeated. In such cases, use an entry that don't contain the value "IU" as its unit if possible.
"""

def prompt_table(text: str) -> str:
  return f"""{PROMPT_TABLE}

  --- TEXT ---
  {text}
  """

def prompt_paragraph(text: str) -> str:
  return f"""{PROMPT_PARAGRAPH}

  --- TEXT ---
  {text}
  """

def prompt_mixed(text: str) -> str:
  return f"""Extract ALL nutrients from this product label content.

  The content has two clearly labelled sections:
  - "## NUTRITION TABLES": structured data — use as primary source
  - "## LABEL TEXT": free text — supplement with anything not already in the tables. 
  There's one exception: If the unit of a nutrient in TABLE is "IU" and the unit in the
  PARAGRAPH is not "IU", then use the nutrient in the PARAGRAPH for value and unit.

  For NUTRITION TABLES section, follow the rules for TABLE prompt: {PROMPT_TABLE}
  For LABEL TEXT section, follow the rules for PARAGRAPH prompt: {PROMPT_PARAGRAPH}

  --- CONTENT ---
  {text}
  """
