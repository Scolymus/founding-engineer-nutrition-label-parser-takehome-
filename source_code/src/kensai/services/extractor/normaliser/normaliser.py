"""Static normalisation lookup — maps common label synonyms to INFOODS Tagnames.

This is the seed of a knowledge base that would grow over time through:
- Batch LLM processing of unknown terms
- Human review of the unknowns queue
- Frequency-ranked reordering of the synonym list
"""

# Maps lowercase stripped variant → INFOODS canonical name
NUTRIENT_LOOKUP: dict[str, str] = {
    # Energy
    "energy": "ENERC",
    "calories": "ENERC",
    "calorie": "ENERC",
    "kcal": "ENERC",
    "energy (kcal)": "ENERC",
    "energy (kj)": "ENERC",
    "total energy": "ENERC",
    # Fat
    "fat": "FAT",
    "total fat": "FAT",
    "lipids": "FAT",
    "total lipids": "FAT",
    "crude fat": "FAT",
    # Saturated fat
    "saturated fat": "FASAT",
    "saturated fatty acids": "FASAT",
    "saturates": "FASAT",
    "saturated": "FASAT",
    # Monounsaturated fat
    "monounsaturated fat": "FAMS",
    "monounsaturated fatty acids": "FAMS",
    "monounsaturates": "FAMS",
    # Polyunsaturated fat
    "polyunsaturated fat": "FAPU",
    "polyunsaturated fatty acids": "FAPU",
    "polyunsaturates": "FAPU",
    # Trans fat
    "trans fat": "FATRANS",
    "trans fatty acids": "FATRANS",
    "trans": "FATRANS",
    # Cholesterol
    "cholesterol": "CHOLE",
    # Carbohydrates
    "carbohydrates": "CHOCDF",
    "carbohydrate": "CHOCDF",
    "total carbohydrates": "CHOCDF",
    "total carbohydrate": "CHOCDF",
    "carbs": "CHOCDF",
    "available carbohydrate": "CHOCDF",
    # Sugars
    "sugars": "SUGAR",
    "sugar": "SUGAR",
    "total sugars": "SUGAR",
    "of which sugars": "SUGAR",
    # Dietary fibre
    "dietary fibre": "FIBTG",
    "dietary fiber": "FIBTG",
    "fibre": "FIBTG",
    "fiber": "FIBTG",
    "total dietary fiber": "FIBTG",
    "total dietary fibre": "FIBTG",
    # Protein
    "protein": "PROCNT",
    "proteins": "PROCNT",
    "crude protein": "PROCNT",
    # Salt / Sodium
    "salt": "NACL",
    "sodium": "NA",
    "sodium (na)": "NA",
    # Potassium
    "potassium": "K",
    "potassium (k)": "K",
    # Calcium
    "calcium": "CA",
    "calcium (ca)": "CA",
    # Iron
    "iron": "FE",
    "iron (fe)": "FE",
    # Magnesium
    "magnesium": "MG",
    # Phosphorus
    "phosphorus": "P",
    # Zinc
    "zinc": "ZN",
    # Vitamins
    "vitamin a": "VITA",
    "vitamin c": "VITC",
    "vitamin c (ascorbic acid)": "VITC",
    "ascorbic acid": "VITC",
    "vitamin d": "VITD",
    "vitamin d3": "VITD",
    "vitamin e": "VITE",
    "vitamin k": "VITK1",
    "vitamin k1": "VITK1",
    "vitamin k2": "VITK2",
    "vitamin b1": "THIA",
    "thiamine": "THIA",
    "vitamin b2": "RIBF",
    "riboflavin": "RIBF",
    "vitamin b3": "NIA",
    "niacin": "NIA",
    "nicotinic acid": "NIA",
    "vitamin b5": "PANTAC",
    "pantothenic acid": "PANTAC",
    "vitamin b6": "VITB6",
    "pyridoxine": "VITB6",
    "vitamin b7": "BIOT",
    "biotin": "BIOT",
    "vitamin b9": "FOL",
    "folate": "FOL",
    "folic acid": "FOL",
    "vitamin b12": "VITB12",
    "cobalamin": "VITB12",
    # Starch
    "starch": "STARCH",
    # Alcohol
    "alcohol": "ALC",
    # Water / Moisture
    "moisture": "WATER",
    "water": "WATER",
}


def normalize(name: str) -> str:
    """Return the INFOODS canonical name for a nutrient label term.

    Falls back to the original stripped name when no match is found.
    Unknown terms should be collected and reviewed to extend NUTRIENT_LOOKUP.
    """
    key = name.strip().lower()
    return NUTRIENT_LOOKUP.get(key, name.strip())
