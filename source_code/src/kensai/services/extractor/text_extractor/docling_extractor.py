"""Docling-based document extraction.

Wraps Docling's DocumentConverter to process product label images and return
structured text separated by content type (tables vs. body text),
along with a classifier that maps the output to a prompt strategy.

I leave this in this structure on porpoise because it could be more complex in
the future if we want to add more complex logic around the Docling output, e.g.
more complex table parsing, image-based extraction, etc.
"""

import os
import struct
import tempfile
import zlib
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
from docling.document_converter import DocumentConverter, ImageFormatOption

from kensai.core import logger
from kensai.schemas.extraction import DoclingOutput

class DoclingExtractor:

    def __init__(self) -> None:
        logger.info("DoclingExtractor: initializing (first run downloads models)...")
        pipeline_options = PdfPipelineOptions(
            do_ocr=True,
            ocr_options=TesseractCliOcrOptions(force_full_page_ocr=True),
            images_scale=2.0,
        )
        self.converter = DocumentConverter(
            format_options={
                InputFormat.IMAGE: ImageFormatOption(
                    pipeline_options=pipeline_options
                )
            }
        )
        self._warmup()
        logger.info("DoclingExtractor ready")

    def _warmup(self) -> None:
        """Convert a dummy image to force all lazy model downloads at startup."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(self._minimal_png())
            tmp = f.name
        try:
            self.converter.convert(tmp)
        except Exception:
            pass
        finally:
            os.unlink(tmp)

    def _minimal_png(self) -> bytes:
        """Generate a small white PNG using only stdlib."""
        def chunk(tag: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        width, height = 64, 64
        raw_data = (b"\x00" + b"\xff\xff\xff" * width) * height

        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw_data))
            + chunk(b"IEND", b"")
        )

    def extract(self, image_path: Path) -> DoclingOutput:
        logger.info(f"Extracting content from {image_path.name}")
        doc = self.converter.convert(str(image_path)).document

        tables = self._extract_tables(doc)
        paragraphs = self._extract_paragraphs(doc)

        logger.info(f"Extracted {len(tables)} table(s) and {len(paragraphs)} paragraph(s)")
        return DoclingOutput(tables=tables, paragraphs=paragraphs)

    def _extract_tables(self, doc) -> list[str]:
        tables = []
        for table in doc.tables:
            try:
                tables.append(table.export_to_markdown())
            except Exception:
                pass
        return tables

    def _extract_paragraphs(self, doc) -> list[str]:
        return [item.text.strip() for item in doc.texts if item.text.strip()]
