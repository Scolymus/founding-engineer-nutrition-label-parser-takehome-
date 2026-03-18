"""Batch runner — sends all images in a directory to the Kensai API.

Usage:
    kensai-run-samples                        # uses defaults
    KENSAI_IMAGES_DIR=/path/to/imgs kensai-run-samples
    KENSAI_API_URL=http://localhost:8000/v1/process kensai-run-samples
"""

import os
import sys
from pathlib import Path
import csv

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

def _join_results(results: list[dict]) -> dict:
    """Produce a structured dataset. CSV or Excel is fine. Save it to output/nutrition_data.csv.

    Args:
        results: list[dict] - The results from the API.
    """
    output_dir = Path("/app/output")
    
    with open(output_dir / "nutrition_data.csv", "w") as f:
        writer = csv.writer(f)
        writer.writerow(["product_image", "nutrient_name_raw", "nutrient_name_standard", "amount", "unit", "per_serving", "percentage_of_daily_value"])
        for result in results:
            for nutrient in result["nutrients"]:
                writer.writerow([result["filename"], nutrient["name"], nutrient["canonical_name"], nutrient["value"], nutrient["unit"], nutrient["per_serving"], nutrient["percentage_of_daily_value"]])

def main() -> None:
    images_dir = Path(os.getenv("KENSAI_IMAGES_DIR", str(_DEFAULT_IMAGES_DIR)))
    api_url = os.getenv("KENSAI_API_URL", _DEFAULT_API_URL)

    images = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in _SUPPORTED)
    if not images:
        print(f"No images found in {images_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"Processing {len(images)} image(s) via {api_url}")

    results = []
    with httpx.Client(timeout=300) as client:
        for img in images:
            print(f"  {img.name} ... ", end="", flush=True)
            try:
                result = _process(client, img, api_url)
                results.append(result)
                print(result.get("status", "?"))
            except httpx.HTTPStatusError as exc:
                print(f"HTTP {exc.response.status_code}: {exc.response.text}")
            except Exception as exc:
                print(f"ERROR: {exc}", file=sys.stderr)

    _join_results(results)

    print("Done.")


if __name__ == "__main__":
    main()
