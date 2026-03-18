from enum import StrEnum

class ContentType(StrEnum):
    TABLE = "table"
    PARAGRAPH = "paragraph"
    MIXED = "mixed"
    EMPTY = "empty"


class ImageContentType(StrEnum):
    JPEG = "image/jpeg"
    JPG = "image/jpg"
    PNG = "image/png"
    WEBP = "image/webp"
    TIFF = "image/tiff"
    BMP = "image/bmp"
