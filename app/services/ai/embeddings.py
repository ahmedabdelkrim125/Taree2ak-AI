import hashlib
import math
import re
from typing import Dict, List

EMBEDDING_DIM = 128

# Bilingual Arabic/Egyptian-dialect <-> canonical concept mapping for genuine semantic overlap
_CONCEPT_SYNONYMS: Dict[str, str] = {
    # potholes
    "حفرة": "CONCEPT_POTHOLE",
    "حفره": "CONCEPT_POTHOLE",
    "حفر": "CONCEPT_POTHOLE",
    "نقرة": "CONCEPT_POTHOLE",
    "نقر": "CONCEPT_POTHOLE",
    "pothole": "CONCEPT_POTHOLE",
    "potholes": "CONCEPT_POTHOLE",
    "hole": "CONCEPT_POTHOLE",
    "crater": "CONCEPT_POTHOLE",
    # road damage
    "اسفلت": "CONCEPT_ROAD_DAMAGE",
    "أسفلت": "CONCEPT_ROAD_DAMAGE",
    "الطريق": "CONCEPT_ROAD",
    "شارع": "CONCEPT_ROAD",
    "طريق": "CONCEPT_ROAD",
    "street": "CONCEPT_ROAD",
    "road": "CONCEPT_ROAD",
    "surface": "CONCEPT_ROAD_DAMAGE",
    "damaged": "CONCEPT_DAMAGED",
    "متضرر": "CONCEPT_DAMAGED",
    "مكسور": "CONCEPT_DAMAGED",
    "مكسر": "CONCEPT_DAMAGED",
    "مكسورة": "CONCEPT_DAMAGED",
    "بايظ": "CONCEPT_DAMAGED",
    "بايظة": "CONCEPT_DAMAGED",
    "broken": "CONCEPT_DAMAGED",
    # sidewalk
    "رصيف": "CONCEPT_SIDEWALK",
    "sidewalk": "CONCEPT_SIDEWALK",
    "pavement": "CONCEPT_SIDEWALK",
    "pedestrian": "CONCEPT_SIDEWALK",
    "مسدود": "CONCEPT_BLOCKED",
    "مقفول": "CONCEPT_BLOCKED",
    "blocked": "CONCEPT_BLOCKED",
    # streetlight
    "إنارة": "CONCEPT_LIGHT",
    "انارة": "CONCEPT_LIGHT",
    "نور": "CONCEPT_LIGHT",
    "كشاف": "CONCEPT_LIGHT",
    "مظلم": "CONCEPT_LIGHT",
    "ضلمة": "CONCEPT_LIGHT",
    "streetlight": "CONCEPT_LIGHT",
    "light": "CONCEPT_LIGHT",
    "lamp": "CONCEPT_LIGHT",
    # traffic sign
    "لافتة": "CONCEPT_SIGN",
    "يافطة": "CONCEPT_SIGN",
    "إشارة": "CONCEPT_SIGN",
    "اشارة": "CONCEPT_SIGN",
    "sign": "CONCEPT_SIGN",
    "traffic": "CONCEPT_SIGN",
    # utility / electric
    "كهرباء": "CONCEPT_ELECTRIC",
    "كهربا": "CONCEPT_ELECTRIC",
    "سلك": "CONCEPT_CABLE",
    "كابل": "CONCEPT_CABLE",
    "cable": "CONCEPT_CABLE",
    "wire": "CONCEPT_CABLE",
    "exposed": "CONCEPT_EXPOSED",
    "مكشوف": "CONCEPT_EXPOSED",
    "عمود": "CONCEPT_POLE",
    "pole": "CONCEPT_POLE",
    "واقع": "CONCEPT_FALLEN",
    "وقع": "CONCEPT_FALLEN",
    "ساقط": "CONCEPT_FALLEN",
    "fallen": "CONCEPT_FALLEN",
    # flooding
    "مياه": "CONCEPT_WATER",
    "ميه": "CONCEPT_WATER",
    "مية": "CONCEPT_WATER",
    "غرق": "CONCEPT_WATER",
    "طفح": "CONCEPT_WATER",
    "flood": "CONCEPT_WATER",
    "flooding": "CONCEPT_WATER",
    "water": "CONCEPT_WATER",
    # obstruction
    "عائق": "CONCEPT_OBSTRUCTION",
    "مخلفات": "CONCEPT_OBSTRUCTION",
    "زبالة": "CONCEPT_OBSTRUCTION",
    "ردم": "CONCEPT_OBSTRUCTION",
    "حجارة": "CONCEPT_OBSTRUCTION",
    "obstruction": "CONCEPT_OBSTRUCTION",
    "debris": "CONCEPT_OBSTRUCTION",
    # size / severity
    "كبيرة": "CONCEPT_LARGE",
    "كبير": "CONCEPT_LARGE",
    "عميقة": "CONCEPT_LARGE",
    "عميق": "CONCEPT_LARGE",
    "خطير": "CONCEPT_LARGE",
    "خطيرة": "CONCEPT_LARGE",
    "large": "CONCEPT_LARGE",
    "deep": "CONCEPT_LARGE",
    "big": "CONCEPT_LARGE",
    # Cairo / Giza landmarks (bilingual)
    "الهرم": "PLACE_HARAM",
    "هرم": "PLACE_HARAM",
    "haram": "PLACE_HARAM",
    "الطالبية": "PLACE_TALBEYA",
    "الطالبيه": "PLACE_TALBEYA",
    "طالبية": "PLACE_TALBEYA",
    "talbeya": "PLACE_TALBEYA",
    "talbiya": "PLACE_TALBEYA",
    "الجيزة": "PLACE_GIZA",
    "جيزة": "PLACE_GIZA",
    "giza": "PLACE_GIZA",
    "المعادي": "PLACE_MAADI",
    "معادي": "PLACE_MAADI",
    "maadi": "PLACE_MAADI",
    "الدقي": "PLACE_DOKKI",
    "دقي": "PLACE_DOKKI",
    "dokki": "PLACE_DOKKI",
    "الزمالك": "PLACE_ZAMALEK",
    "zamalek": "PLACE_ZAMALEK",
    "مدينة": "PLACE_CITY",
    "نصر": "PLACE_NASR",
    "nasr": "PLACE_NASR",
}


def _normalize_arabic(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[\u0617-\u061A\u064B-\u0652]", "", text)  # diacritics
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return text


def compute_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """Deterministic bilingual Arabic/English semantic hashed vector embedding (normalized)."""
    normalized = _normalize_arabic(text)
    tokens = re.findall(r"[\w\u0600-\u06FF]+", normalized)
    vec = [0.0] * dim

    features: List[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"tok:{tok}", 1.0))
        stripped = tok[2:] if tok.startswith("ال") and len(tok) > 3 else tok
        if stripped != tok:
            features.append((f"tok:{stripped}", 1.0))
        for key in (tok, stripped):
            concept = _CONCEPT_SYNONYMS.get(key) or _CONCEPT_SYNONYMS.get(_normalize_arabic(key))
            if concept:
                features.append((f"c:{concept}", 2.8))
        # Character 3-grams for partial Arabic morphology matching
        if len(stripped) >= 4:
            for i in range(len(stripped) - 2):
                features.append((f"ng:{stripped[i:i+3]}", 0.35))

    for feat, weight in features:
        h = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(h[:4], "big") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))
