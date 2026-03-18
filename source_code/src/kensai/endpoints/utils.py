"""File upload utilities for API endpoints."""

import shutil
import tempfile
from collections.abc import Generator
from pathlib import Path

from fastapi import HTTPException, UploadFile, status, Depends

from kensai.schemas import ImageContentType

_ALLOWED = {ct.value for ct in ImageContentType}


def valid_image(file: UploadFile) -> UploadFile:
    if file.content_type not in _ALLOWED:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Unsupported media type.")
    return file


def get_image_path(file: UploadFile = Depends(valid_image)) -> Generator[Path, None, None]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / (file.filename or "upload")
        with tmp_path.open("wb") as fh:
            shutil.copyfileobj(file.file, fh)
        yield tmp_path
