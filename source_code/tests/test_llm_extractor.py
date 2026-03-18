"""
Tests for kensai.services.extractor.data_extractor.LlmExtractor

UNIT TESTS (mock BaseProvider)
-------------------------------
- Correct prompt template is selected per ContentType
  (TABLE → PROMPT_TABLE, PARAGRAPH → PROMPT_PARAGRAPH, MIXED → PROMPT_MIXED)

- When provider.create() returns a valid ExtractionResult object,
  it is returned directly without JSON parsing

- When response.response is not an ExtractionResult,
  falls back to model_validate_json(response.raw_response)

- Default LlmRequestOptions() is used when none is passed;
  caller-supplied options are forwarded as-is

- provider.create() is called with the correct model
"""
