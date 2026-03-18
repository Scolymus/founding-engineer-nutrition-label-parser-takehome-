"""
Tests for kensai.services.extractor.LabelExtractor

UNIT TESTS (mock DoclingExtractor + LlmExtractor)
--------------------------------------------------
- When DoclingOutput.data_type == EMPTY, process() returns status="empty"
  without calling the LLM

- Happy path: DoclingExtractor and LlmExtractor both succeed →
  status="ok", nutrients list matches, CSV written to output_dir

- When LlmExtractor raises, process() catches the exception and
  returns status="error" with error message set

- _normalise() overwrites canonical_name on every row using normalize(),
  leaving other fields untouched

- _save_csv() writes a valid CSV with the expected header and one row per nutrient;
  per_serving / per_100g appear as empty string when None
"""
