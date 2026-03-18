from dataclasses import dataclass, field
from .enums import ContentType
from pydantic import BaseModel, Field


@dataclass
class DoclingOutput:
    tables: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)

    @property
    def has_tables(self) -> bool:
        return bool(self.tables)

    @property
    def has_paragraphs(self) -> bool:
        return bool(self.paragraphs)
    
    @property
    def data_type(self) -> ContentType:
        if self.has_tables and self.has_paragraphs:
            return ContentType.MIXED
        if self.has_tables:
            return ContentType.TABLE
        if self.has_paragraphs:
            return ContentType.PARAGRAPH
        return ContentType.EMPTY

    def full_text(self) -> str:
        parts = []
        if self.tables:
            parts.append("## NUTRITION TABLES\n\n" + "\n\n".join(self.tables))
        if self.paragraphs:
            parts.append("## LABEL TEXT\n\n" + "\n\n".join(self.paragraphs))
        return "\n\n".join(parts).strip()


class NutrientRow(BaseModel):
    name: str = Field(description="Nutrient name as it appears on the label")
    canonical_name: str | None = Field(default=None, description="Normalised INFOODS canonical name")
    value: str | None = Field(default=None, description="Numeric value or non-numeric token (e.g. 'trace', '<5'); null for category headers")
    unit: str = Field(description="Unit of measurement (g, mg, µg, kcal, IU, …). Cannot be percentage (%).")
    per_serving: str | None = Field(default=None, description="Value per serving if present")
    per_100g: str | None = Field(default=None, description="Value per 100 g/ml if present")
    percentage_of_daily_value: str | None = Field(default=None, description="Percentage of daily value if present")


class ExtractionResult(BaseModel):
    product_name: str | None = Field(default=None, description="Product name if detectable")
    nutrients: list[NutrientRow] = Field(default_factory=list)


class ProcessResponse(BaseModel):
    filename: str
    status: str
    product_name: str | None = None
    nutrients: list[NutrientRow] = Field(default_factory=list)
    error: str | None = None
