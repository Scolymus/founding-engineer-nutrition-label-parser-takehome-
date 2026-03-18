"""
Tests for kensai.services.extractor.normaliser.normalize

UNIT TESTS
----------
- Known synonyms resolve to the correct INFOODS Tagname
  e.g. "total fat" → "FAT", "saturates" → "FASAT", "ascorbic acid" → "VITC"

- Lookup is case-insensitive and strips surrounding whitespace
  e.g. "  SODIUM  " and "sodium" both return "NA"

- Unknown terms pass through as-is (stripped), not raising
  e.g. "Lutein", "Inositol" → returned unchanged

- All entries in NUTRIENT_LOOKUP are self-consistent
  (parametrize over the dict to catch typos in the mapping itself)
"""
