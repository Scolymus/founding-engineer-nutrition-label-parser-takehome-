"""LabelExtractor — orchestrates the full extraction pipeline for one image."""

import csv
from pathlib import Path

from kensai.core import logger
from kensai.libraries.llm import LlmModelQwen, LlmProviders, LlmProvider
from kensai.schemas.extraction import ExtractionResult, NutrientRow, ProcessResponse

from kensai.schemas.extraction import ContentType
from kensai.schemas.llm.enums import LlmModel

from .data_extractor import LlmExtractor
from .normaliser.normaliser import normalize
from .text_extractor import DoclingExtractor
from kensai.core.config import settings
from kensai.libraries.llm import LlmModelAnthropic, LlmModelOpenAI

class LabelExtractor:
    def __init__(self, output_dir: str = "/app/output") -> None:
        model = self._model_from_settings()
        provider = LlmProviders.get_for_model(model)
        self._docling = DoclingExtractor()
        self._llm = LlmExtractor(provider=provider, model=model)
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    def _model_from_settings(self) -> LlmModel:
        if settings.llm_provider == LlmProvider.ANTHROPIC:
            return LlmModelAnthropic.SONNET_4_6
        if settings.llm_provider == LlmProvider.OPENAI:
            return LlmModelOpenAI.GPT5
        for member in LlmModelQwen:
            if member.value == settings.qwen_model:
                return member
        return LlmModelQwen.QWEN_2_5_VL_7B

    async def process(self, image_path: Path) -> ProcessResponse:
        filename = image_path.name
        try:
            docling_output = self._docling.extract(image_path)

            if docling_output.data_type == ContentType.EMPTY:
                logger.warning(f"No content extracted from {filename}")
                self._save_csv(filename, ExtractionResult(product_name="", nutrients=[]))
                return ProcessResponse(filename=filename, status="empty")

            logger.info(f"Docling output for {filename}: {docling_output.full_text()}")

            extraction = await self._llm.extract(
                text=docling_output.full_text(),
                content_type=docling_output.data_type,
            )

            normalised = self._normalise(extraction)
            self._save_csv(filename, normalised)

            return ProcessResponse(
                filename=filename,
                status="ok",
                product_name=extraction.product_name,
                nutrients=normalised.nutrients,
            )

        except Exception as exc:
            logger.exception(f"Extraction failed for {filename}: {exc}")
            return ProcessResponse(filename=filename, status="error", error=str(exc))

    def _normalise(self, extraction: ExtractionResult) -> ExtractionResult:
        return ExtractionResult(
            product_name=extraction.product_name,
            nutrients=[
                row.model_copy(update={"canonical_name": normalize(row.name)})
                for row in extraction.nutrients
            ],
        )

    def _save_csv(self, filename: str, extraction: ExtractionResult) -> None:
        out_path = self._output_dir / f"{Path(filename).stem}.csv"
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=["name", "canonical_name", "value", "unit", "per_serving", "per_100g", "percentage_of_daily_value"],
            )
            writer.writeheader()
            for row in extraction.nutrients:
                writer.writerow(row.model_dump())
        logger.info(f"Saved CSV to {out_path}")
