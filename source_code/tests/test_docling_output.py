"""
Tests for kensai.schemas.extraction.DoclingOutput

UNIT TESTS (no I/O, just the dataclass logic)
---------------------------------------------
- data_type == TABLE when tables present, paragraphs empty
- data_type == PARAGRAPH when paragraphs present, tables empty
- data_type == MIXED when both present
- data_type == EMPTY when both empty

- full_text() joins tables + paragraphs with double newline
- full_text() returns empty string when both lists are empty

- has_tables / has_paragraphs properties reflect list emptiness correctly
"""
