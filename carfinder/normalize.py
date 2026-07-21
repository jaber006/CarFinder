"""Rule-based normalization of listing titles into (make, model, variant, bands).

Titles look like:
    "2015 Mercedes-Benz GLE-Class GLE350 d 4x4 Coupe (Diesel) (Auto)"
    "2012 Volkswagen Golf R Petrol (WOVR - Repairable)"
    "2020 Toyota Corolla DX Comfort Petrol"

Strategy: extract year (19xx/20xx), match make against a known-makes table
(multi-word makes first), match model against the make's model list, and
normalize the remainder into a canonical variant string.
"""
import re
from typing import Optional, Tuple

# Multi-word makes must come before single-word prefixes at match time —
# list is checked longest-first.
KNOWN_MAKES = {
    "MERCEDES-BENZ": ["MERCEDES-BENZ", "MERCEDES BENZ", "MERCEDES"],
    "LAND ROVER": ["LAND ROVER"],
    "RANGE ROVER": ["RANGE ROVER"],  # Grays sometimes titles these without "Land Rover"
    "ALFA ROMEO": ["ALFA ROMEO"],
    "ASTON MARTIN": ["ASTON MARTIN"],
    "GREAT WALL": ["GREAT WALL", "GWM"],
    "BMW": ["BMW"],
    "VOLKSWAGEN": ["VOLKSWAGEN", "VW"],
    "TOYOTA": ["TOYOTA"],
    "MAZDA": ["MAZDA"],
    "HYUNDAI": ["HYUNDAI"],
    "KIA": ["KIA"],
    "SUBARU": ["SUBARU"],
    "HONDA": ["HONDA"],
    "NISSAN": ["NISSAN"],
    "FORD": ["FORD"],
    "HOLDEN": ["HOLDEN"],
    "MITSUBISHI": ["MITSUBISHI"],
    "AUDI": ["AUDI"],
    "TESLA": ["TESLA"],
    "PORSCHE": ["PORSCHE"],
    "LEXUS": ["LEXUS"],
    "VOLVO": ["VOLVO"],
    "SUZUKI": ["SUZUKI"],
    "ISUZU": ["ISUZU"],
    "JEEP": ["JEEP"],
    "SKODA": ["SKODA"],
    "RENAULT": ["RENAULT"],
    "PEUGEOT": ["PEUGEOT"],
    "MINI": ["MINI"],
    "MG": ["MG"],
    "BYD": ["BYD"],
    "LDV": ["LDV"],
    "SSANGYONG": ["SSANGYONG"],
    "CHERY": ["CHERY"],
    "KTM": ["KTM"],
    "YAMAHA": ["YAMAHA"],
    "KAWASAKI": ["KAWASAKI"],
}

# Models per make. Multi-word models first (matched longest-first).
KNOWN_MODELS = {
    "BMW": ["M2", "M3", "M4", "M5", "M8", "X1", "X3", "X5", "X6", "Z4",
            "1 SERIES", "2 SERIES", "3 SERIES", "4 SERIES", "5 SERIES",
            "118", "120", "125", "128", "220", "230", "318", "320", "328",
            "330", "335", "340", "420", "430", "520", "530", "540"],
    "TOYOTA": ["GR YARIS", "GR COROLLA", "GR SUPRA", "GR86", "COROLLA CROSS",
               "LANDCRUISER PRADO", "LANDCRUISER", "COROLLA", "CAMRY", "RAV4",
               "RAV 4", "YARIS", "HILUX", "KLUGER", "86", "SUPRA", "AURION",
               "FORTUNER", "C-HR", "PRADO", "TARAGO", "HIACE"],
    "VOLKSWAGEN": ["GOLF", "POLO", "TIGUAN ALLSPACE", "TIGUAN", "PASSAT",
                   "AMAROK", "T-ROC", "TOUAREG", "CADDY", "TRANSPORTER"],
    "MAZDA": ["CX-3", "CX-30", "CX-5", "CX-8", "CX-9", "CX3", "CX5", "CX9",
              "MX-5", "BT-50", "2", "3", "6"],
    "HYUNDAI": ["I30", "I20", "I40", "TUCSON", "SANTA FE", "KONA", "ELANTRA",
                "ACCENT", "VENUE", "PALISADE", "ILOAD"],
    "KIA": ["CERATO", "SPORTAGE", "SORENTO", "SELTOS", "PICANTO", "RIO",
            "STINGER", "CARNIVAL", "EV6"],
    "SUBARU": ["WRX STI", "WRX", "IMPREZA", "FORESTER", "OUTBACK", "LIBERTY",
               "BRZ", "XV", "LEVORG"],
    "HONDA": ["CR-V", "CRV", "CIVIC", "ACCORD", "HR-V", "HRV", "JAZZ", "ODYSSEY"],
    "MERCEDES-BENZ": ["GLE-CLASS", "GLC-CLASS", "GLA-CLASS", "C-CLASS", "E-CLASS",
                      "S-CLASS", "A-CLASS", "B-CLASS", "GLE", "GLC", "GLA", "SLK",
                      "CLA", "CLS", "VITO", "SPRINTER", "560SEL", "C200", "C250",
                      "C63", "E63", "A45", "A250", "SLK 200"],
    "NISSAN": ["350Z", "370Z", "GT-R", "NAVARA", "X-TRAIL", "XTRAIL", "QASHQAI",
               "PATROL", "PULSAR", "JUKE", "LEAF", "SKYLINE"],
    "FORD": ["MUSTANG", "RANGER RAPTOR", "RANGER", "FALCON", "FOCUS", "FIESTA",
             "TERRITORY", "EVEREST", "ESCAPE", "MONDEO", "TRANSIT"],
    "LAND ROVER": ["DISCOVERY SPORT", "DISCOVERY", "DEFENDER", "FREELANDER",
                   "RANGE ROVER EVOQUE", "RANGE ROVER SPORT", "RANGE ROVER VELAR",
                   "RANGE ROVER"],
    "RANGE ROVER": ["SPORT", "EVOQUE", "VELAR", "VOGUE"],
    "AUDI": ["RS3", "RS4", "RS5", "S3", "S4", "S5", "A1", "A3", "A4", "A5",
             "A6", "Q2", "Q3", "Q5", "Q7", "TT"],
    "TESLA": ["MODEL 3", "MODEL Y", "MODEL S", "MODEL X"],
    "HOLDEN": ["COMMODORE", "ASTRA", "CRUZE", "CAPTIVA", "COLORADO", "BARINA",
               "TRAX", "UTE"],
    "MITSUBISHI": ["TRITON", "OUTLANDER", "ASX", "PAJERO SPORT", "PAJERO",
                   "LANCER", "ECLIPSE CROSS", "MIRAGE"],
}

# Noise tokens stripped from variants (drivetrain/body/fuel descriptors that
# don't distinguish trim level for valuation purposes)
VARIANT_NOISE = {
    "PETROL", "DIESEL", "HYBRID", "ELECTRIC", "TURBO", "AUTO", "AUTOMATIC",
    "MANUAL", "DCT", "CVT", "4X4", "4X2", "4WD", "AWD", "FWD", "RWD", "2WD",
    "SEDAN", "HATCHBACK", "HATCH", "WAGON", "COUPE", "UTE", "UTILITY", "VAN",
    "SUV", "CAB", "CHASSIS", "DUAL", "SINGLE", "MY", "SERIES", "II", "MK",
    "4CYL", "6CYL", "8CYL", "4DR", "5DR", "2DR", "3DR", "4D", "5D",
    "5SEAT", "5SEATS", "7SEAT", "7SEATS", "6SP", "7SP", "8SP", "10SP",
}

# Canonical variant names for cars where trim hugely moves price
VARIANT_CANON = {
    ("BMW", "M2"): {"COMPETITION": "COMPETITION", "CS": "CS", "PURE": "PURE"},
    ("VOLKSWAGEN", "GOLF"): {"R": "R", "GTI": "GTI", "R-LINE": "R-LINE"},
    ("SUBARU", "WRX"): {"STI": "STI", "TS": "STI"},
    ("TOYOTA", "COROLLA"): {"ZR": "ZR", "SX": "SX", "ASCENT": "ASCENT",
                            "ASCENT SPORT": "ASCENT SPORT", "DX": "DX"},
    ("TOYOTA", "RAV4"): {"EDGE": "EDGE", "CRUISER": "CRUISER", "GXL": "GXL",
                         "GX": "GX", "XSE": "XSE"},
    ("MAZDA", "CX-5"): {"AKERA": "AKERA", "GT": "GT", "TOURING": "TOURING",
                        "MAXX SPORT": "MAXX SPORT", "MAXX": "MAXX"},
    ("HYUNDAI", "I30"): {"N LINE": "N-LINE", "N-LINE": "N-LINE", "N": "N",
                         "ACTIVE": "ACTIVE", "ELITE": "ELITE", "PREMIUM": "PREMIUM"},
}

YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
KM_RE = re.compile(
    r"(?:indicated\s+)?odometer(?:\s+reading)?\s*[:\-]?\s*([\d,\.]+)\s*(?:km)?",
    re.IGNORECASE,
)
KM_INLINE_RE = re.compile(r"\b([\d]{1,3}(?:[,\.]\d{3})+|\d{4,6})\s*(?:km|kms|kilometres)\b",
                          re.IGNORECASE)


def _clean(text: str) -> str:
    text = re.sub(r"\(.*?\)", " ", text)  # drop parentheticals: (Diesel) (Auto) (WOVR..)
    text = re.sub(r"[^A-Za-z0-9\- ]", " ", text)
    return re.sub(r"\s+", " ", text).strip().upper()


def extract_year(title: str) -> Optional[int]:
    m = YEAR_RE.search(title)
    return int(m.group(1)) if m else None


def extract_make(cleaned: str) -> Tuple[Optional[str], str]:
    """Return (canonical_make, remainder_after_make)."""
    candidates = []
    for canon, aliases in KNOWN_MAKES.items():
        for alias in aliases:
            idx = cleaned.find(alias)
            if idx >= 0:
                candidates.append((idx, -len(alias), alias, canon))
    if not candidates:
        return None, cleaned
    candidates.sort()  # earliest position wins; longer alias wins ties
    idx, _, alias, canon = candidates[0]
    remainder = cleaned[idx + len(alias):].strip()
    return canon, remainder


def extract_model(make: str, remainder: str) -> Tuple[Optional[str], str]:
    models = sorted(KNOWN_MODELS.get(make, []), key=len, reverse=True)
    for model in models:
        m = re.search(rf"(?:^|\s){re.escape(model)}(?:\s|$)", remainder)
        if m:
            rest = (remainder[: m.start()] + " " + remainder[m.end():]).strip()
            return model.replace("RAV 4", "RAV4"), rest
    # Fallback: first token is the model
    tokens = remainder.split()
    if tokens:
        return tokens[0], " ".join(tokens[1:])
    return None, ""


def normalize_variant(make: Optional[str], model: Optional[str], rest: str) -> Optional[str]:
    tokens = [t for t in rest.split() if t not in VARIANT_NOISE and not t.isdigit()
              and not re.fullmatch(r"\d+(?:CC|KW|L|HP)", t)
              and not re.fullmatch(r"\d\.\d+L?", t)]
    variant = " ".join(tokens).strip() or None
    canon_table = VARIANT_CANON.get((make, model), {})
    if canon_table:
        # Longest canonical key found anywhere in the variant string wins
        found = [(len(k), v) for k, v in canon_table.items()
                 if variant and re.search(rf"(?:^|\s){re.escape(k)}(?:\s|$)", variant)]
        if found:
            return max(found)[1]
    return variant


def extract_km(text: str) -> Optional[int]:
    for regex in (KM_RE, KM_INLINE_RE):
        m = regex.search(text)
        if m:
            try:
                km = int(float(m.group(1).replace(",", "")))
                if 0 < km < 1_000_000:
                    return km
            except ValueError:
                continue
    return None


def parse_title(title: str) -> dict:
    """Parse a listing title into make/model/variant/year fields."""
    year = extract_year(title)
    cleaned = _clean(title)
    if year:
        cleaned = cleaned.replace(str(year), " ", 1).strip()
    make, remainder = extract_make(cleaned)
    model, rest = extract_model(make, remainder) if make else (None, "")
    variant = normalize_variant(make, model, rest)
    return {
        "year": year,
        "make": make,
        "model": model,
        "variant_raw": rest or None,
        "variant_norm": variant,
    }


# -- risk flags -------------------------------------------------------------

RISK_PATTERNS = {
    "statutory": r"statutory\s+write[\s\-]?off",
    "wovr": r"\bWOVR\b|written[\s\-]?off\s+vehicle\s+register|repairable\s+write[\s\-]?off",
    "flood": r"\bflood\b|water\s+damage|\binundat",
    "hail": r"\bhail\b",
    "not_running": r"engine\s+turns\s+over\s*[:\-]?\s*no|not\s+(?:running|drivable|driveable)|"
                   r"engine\s+cuts\s+out|does\s+not\s+start|non[\s\-]?runner|tilt\s+tray\s+required",
    "for_parts": r"for\s+parts|parts\s+only|wrecking",
    "no_books": r"no\s+service\s+history|no\s+(?:log\s*)?books|owners?\s+manual\s*[:\-]?\s*no",
    "no_key": r"(?:spare\s+)?keys?\s*[:\-]?\s*no\b|no\s+keys?\b",
    "unregistered": r"unregistered|sold\s+without\s+plates|no\s+rego",
    "damage": r"\bdamage[ds]?\b|dents?\b|scratches\b|cracked\b",
    "warning_lights": r"warning\s+lights?|check\s+engine|engine\s+light",
}


def detect_risk_flags(text: str) -> list:
    """Scan title+description text for risk keywords. Statutory implies wovr."""
    found = []
    for flag, pattern in RISK_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            found.append(flag)
    if "statutory" in found and "wovr" in found:
        found.remove("wovr")  # don't double-count; statutory is the severe one
    return found
