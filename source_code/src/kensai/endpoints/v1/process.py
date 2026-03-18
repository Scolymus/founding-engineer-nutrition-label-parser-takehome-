"""V1 process endpoint."""

from pathlib import Path

from fastapi import APIRouter, Depends

from kensai.core.initialize import get_extractor
from kensai.endpoints.errors import handle_endpoint_errors, standard_error_responses
from kensai.endpoints.utils import get_image_path
from kensai.schemas import ProcessResponse
from kensai.services.extractor.service import LabelExtractor

router = APIRouter()


@router.post(
    "/process",
    response_model=ProcessResponse,
    summary="Extract nutritional data from a product label image",
    responses=standard_error_responses(),
)
@handle_endpoint_errors(
    service_name="pipeline",
    error_message="Failed to process label image",
)
async def process_label(
    image_path: Path = Depends(get_image_path),
    extractor: LabelExtractor = Depends(get_extractor),
) -> ProcessResponse:
    """Accept a product label image, run it through the extraction pipeline, and return
    structured nutritional data.

    The pipeline runs in three stages:
    1. **Docling extraction** — layout analysis and OCR on the image, producing structured
       text separated into tables and free-text paragraphs.
    2. **LLM extraction** — the text is classified by content type (table / paragraph / mixed)
       and sent to the configured LLM with the appropriate prompt to obtain a structured
       ``ExtractionResult``.
    3. **Normalisation** — nutrient names are mapped to INFOODS canonical Tagnames. The
       result is written to a CSV file in the configured output directory and returned
       in the response body.
    """
    return await extractor.process(image_path)
