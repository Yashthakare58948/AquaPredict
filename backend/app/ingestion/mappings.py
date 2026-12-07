"""Name normalisation and administrative mappings used across ingestion."""

from __future__ import annotations

import re
import unicodedata

DISTRICT_ALIASES = {
    "ahmadnagar": "Ahmednagar",
    "ahmednagar": "Ahmednagar",
    "ahilyanagar": "Ahmednagar",
    "amravati": "Amravati",
    "amaravati": "Amravati",
    "amravti": "Amravati",
    "aurangabad": "Aurangabad",
    "chhatrapati sambhajinagar": "Aurangabad",
    "chhatrapat sambhajinagar": "Aurangabad",
    "sambhajinagar": "Aurangabad",
    "bid": "Beed",
    "beed": "Beed",
    "buldana": "Buldhana",
    "buldhana": "Buldhana",
    "dharashiv": "Osmanabad",
    "osmanabad": "Osmanabad",
    "gondia": "Gondia",
    "gondiya": "Gondia",
    "mumbai": "Mumbai",
    "mumbai city": "Mumbai",
    "suburban mumbai": "Mumbai Suburban",
    "mumbai suburban": "Mumbai Suburban",
    "nasik": "Nashik",
    "nashik": "Nashik",
    "raigarh": "Raigad",
    "raigad": "Raigad",
    "sindudurg": "Sindhudurg",
    "sindhudurg": "Sindhudurg",
    "yavatmal": "Yavatmal",
    "wardha": "Wardha",
    "washim": "Washim",
    "thane": "Thane",
    "palghar": "Palghar",
    "ratnagiri": "Ratnagiri",
    "sangli": "Sangli",
    "satara": "Satara",
    "solapur": "Solapur",
    "kolhapur": "Kolhapur",
    "pune": "Pune",
    "jalgaon": "Jalgaon",
    "jalna": "Jalna",
    "nandurbar": "Nandurbar",
    "nanded": "Nanded",
    "parbhani": "Parbhani",
    "hingoli": "Hingoli",
    "latur": "Latur",
    "nagpur": "Nagpur",
    "bhandara": "Bhandara",
    "chandrapur": "Chandrapur",
    "gadchiroli": "Gadchiroli",
    "akola": "Akola",
    "dhule": "Dhule",
}

STATE_ALIASES = {
    "andaman & nicobar (ut)": "Andaman And Nicobar Islands",
    "andaman and nicobar islands": "Andaman And Nicobar Islands",
    "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam",
    "bihar": "Bihar",
    "chandigarh (ut)": "Chandigarh",
    "chandigarh": "Chandigarh",
    "chhattisgarh": "Chhattisgarh",
    "dadra & nagar haveli and daman & diu (ut)": "Dadra And Nagar Haveli And Daman And Diu",
    "dadra and nagar haveli and daman and diu": "Dadra And Nagar Haveli And Daman And Diu",
    "delhi": "Delhi",
    "nct of delhi": "Delhi",
    "goa": "Goa",
    "gujarat": "Gujarat",
    "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh",
    "jammu & kashmir (ut)": "Jammu And Kashmir",
    "jammu and kashmir": "Jammu And Kashmir",
    "jharkhand": "Jharkhand",
    "karnataka": "Karnataka",
    "kerala": "Kerala",
    "ladakh (ut)": "Ladakh",
    "ladakh": "Ladakh",
    "lakshadweep (ut)": "Lakshadweep",
    "lakshadweep": "Lakshadweep",
    "madhya pradesh": "Madhya Pradesh",
    "maharashtra": "Maharashtra",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "odisha": "Odisha",
    "puducherry (ut)": "Puducherry",
    "puducherry": "Puducherry",
    "punjab": "Punjab",
    "rajasthan": "Rajasthan",
    "sikkim": "Sikkim",
    "tamil nadu": "Tamil Nadu",
    "telangana": "Telangana",
    "tripura": "Tripura",
    "uttar pradesh": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand",
    "west bengal": "West Bengal",
}

SUBDIVISION_DISTRICTS = {
    "Konkan & Goa": {
        "Mumbai",
        "Mumbai Suburban",
        "Thane",
        "Palghar",
        "Raigad",
        "Ratnagiri",
        "Sindhudurg",
    },
    "Madhya Maharashtra": {
        "Pune",
        "Satara",
        "Sangli",
        "Solapur",
        "Kolhapur",
        "Nashik",
        "Dhule",
        "Nandurbar",
        "Jalgaon",
        "Ahmednagar",
    },
    "Marathwada": {
        "Aurangabad",
        "Jalna",
        "Beed",
        "Parbhani",
        "Hingoli",
        "Nanded",
        "Latur",
        "Osmanabad",
    },
    "Vidarbha": {
        "Amravati",
        "Akola",
        "Buldhana",
        "Yavatmal",
        "Washim",
        "Nagpur",
        "Wardha",
        "Bhandara",
        "Gondia",
        "Chandrapur",
        "Gadchiroli",
    },
}

REGION_DISTRICTS = {
    "Nagpur": {"Bhandara", "Chandrapur", "Gadchiroli", "Gondia", "Nagpur", "Wardha"},
    "Amravati": {"Akola", "Amravati", "Buldhana", "Yavatmal", "Washim"},
    "Chhatrapati Sambhajinagar": {
        "Aurangabad",
        "Beed",
        "Hingoli",
        "Jalna",
        "Latur",
        "Nanded",
        "Parbhani",
        "Osmanabad",
    },
    "Nashik": {"Ahmednagar", "Dhule", "Jalgaon", "Nandurbar", "Nashik"},
    "Pune": {"Kolhapur", "Pune", "Sangli", "Satara", "Solapur"},
    "Konkan": {"Mumbai", "Mumbai Suburban", "Palghar", "Raigad", "Ratnagiri", "Sindhudurg", "Thane"},
}

DISTRICT_SUBDIVISION = {
    district: subdivision
    for subdivision, districts in SUBDIVISION_DISTRICTS.items()
    for district in districts
}

DISTRICT_REGION = {
    district: region for region, districts in REGION_DISTRICTS.items() for district in districts
}


def strip_accents(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", value) if not unicodedata.combining(char)
    )


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    value = strip_accents(str(value)).lower()
    value = value.replace("&", " and ")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_district(value: str | None) -> str | None:
    key = normalize_text(value)
    if not key:
        return None
    if key in DISTRICT_ALIASES:
        return DISTRICT_ALIASES[key]
    # Fall back to title case for names already in LGD form.
    return " ".join(part.capitalize() for part in key.split())


def normalize_state(value: str | None) -> str | None:
    key = normalize_text(value)
    if not key:
        return None
    if key.endswith(" ut"):
        key = key[:-3].strip()
    if key in STATE_ALIASES:
        return STATE_ALIASES[key]
    return " ".join(part.capitalize() for part in key.split())


def normalize_dam_name(value: str | None) -> str:
    key = normalize_text(value)
    for token in (
        "dam",
        "project",
        "h l b",
        "hlb",
        "l t b",
        "ltb",
        "l l b",
        "llb",
        "p u weir",
        "pu weir",
        "weir",
        "barrage",
        "major",
        "medium",
        "minor",
        "lift",
        "irrigation",
        "hep",
    ):
        key = re.sub(rf"\b{re.escape(token)}\b", " ", key)
    return re.sub(r"\s+", " ", key).strip()


def dam_match_variants(value: str | None) -> list[str]:
    base = normalize_dam_name(value)
    variants = [base]
    words = base.split()
    if len(words) > 2:
        variants.append(" ".join(words[:2]))
    if len(words) > 1:
        variants.append(words[0])
    seen = []
    for item in variants:
        if item and item not in seen:
            seen.append(item)
    return seen
