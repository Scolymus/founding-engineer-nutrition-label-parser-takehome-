"""Batch runner — sends all images in a directory to the Kensai API.

Usage:
    kensai-run-samples                        # uses defaults
    KENSAI_IMAGES_DIR=/path/to/imgs kensai-run-samples
    KENSAI_API_URL=http://localhost:8000/v1/process kensai-run-samples
"""

import os
import sys
from pathlib import Path

import httpx

_DEFAULT_IMAGES_DIR = Path("/app/Sample_images")
_DEFAULT_API_URL = "http://localhost:8000/v1/process"
_SUPPORTED = {".png", ".jpg", ".jpeg"}
_CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def _process(client: httpx.Client, image_path: Path, api_url: str) -> dict:
    content_type = _CONTENT_TYPES[image_path.suffix.lower()]
    with image_path.open("rb") as f:
        response = client.post(api_url, files={"file": (image_path.name, f, content_type)})
    response.raise_for_status()
    return response.json()


def main() -> None:
    images_dir = Path(os.getenv("KENSAI_IMAGES_DIR", str(_DEFAULT_IMAGES_DIR)))
    api_url = os.getenv("KENSAI_API_URL", _DEFAULT_API_URL)

    images = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in _SUPPORTED)
    if not images:
        print(f"No images found in {images_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"Processing {len(images)} image(s) via {api_url}")

    with httpx.Client(timeout=300) as client:
        for img in images:
            print(f"  {img.name} ... ", end="", flush=True)
            try:
                result = _process(client, img, api_url)
                print(result.get("status", "?"))
            except httpx.HTTPStatusError as exc:
                print(f"HTTP {exc.response.status_code}: {exc.response.text}")
            except Exception as exc:
                print(f"ERROR: {exc}", file=sys.stderr)

    print("Done.")


if __name__ == "__main__":
    main()
