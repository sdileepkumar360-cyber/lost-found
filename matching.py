"""Explainable image, text, location, category and time matching."""

from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


LOCATION_GROUPS = {
    "library": {"library", "central library", "college library"},
    "canteen": {"canteen", "cafeteria", "food court"},
    "computer lab": {"computer lab", "computer laboratory", "lab"},
    "auditorium": {"auditorium", "seminar hall"},
    "sports ground": {"sports ground", "ground", "stadium"},
    "bus stop": {"college bus stop", "bus stop", "bus stand"},
}


def analyze_image(upload_bytes: bytes) -> dict[str, Any]:
    """Create a compact fingerprint using a perceptual hash and dominant colors."""
    image = Image.open(io.BytesIO(upload_bytes)).convert("RGB")
    image.thumbnail((512, 512))
    small = image.resize((8, 8)).convert("L")
    pixels = list(small.getdata())
    average = sum(pixels) / len(pixels)
    bits = "".join("1" if pixel >= average else "0" for pixel in pixels)
    perceptual_hash = f"{int(bits, 2):016x}"

    palette = image.resize((32, 32)).quantize(colors=4)
    colors = palette.convert("RGB").getcolors(maxcolors=1024) or []
    dominant = [color for _, color in sorted(colors, reverse=True)[:3]]
    dominant_hex = ["#%02x%02x%02x" % color for color in dominant]
    return {
        "image_hash": perceptual_hash,
        "dominant_colors": dominant_hex,
        "width": image.width,
        "height": image.height,
        "sha256": hashlib.sha256(upload_bytes).hexdigest(),
    }


def hamming_similarity(first: str | None, second: str | None) -> float:
    if not first or not second or len(first) != len(second):
        return 0.0
    differences = sum(a != b for a, b in zip(first, second))
    return max(0.0, 1.0 - differences / len(first))


def text_similarity(first: str, second: str) -> float:
    if not first.strip() or not second.strip():
        return 0.0
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([first, second])
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def location_similarity(first: str, second: str) -> float:
    first_lower = first.lower().strip()
    second_lower = second.lower().strip()
    if first_lower == second_lower:
        return 1.0

    def group(value: str) -> str | None:
        for name, aliases in LOCATION_GROUPS.items():
            if value in aliases or any(alias in value for alias in aliases):
                return name
        return None

    if group(first_lower) and group(first_lower) == group(second_lower):
        return 0.85
    common = set(first_lower.split()) & set(second_lower.split())
    return 0.35 if common else 0.0


def date_similarity(lost_time: str, found_time: str) -> float:
    lost = datetime.fromisoformat(lost_time)
    found = datetime.fromisoformat(found_time)
    if found < lost:
        return 0.0
    hours = (found - lost).total_seconds() / 3600
    if hours <= 24:
        return 1.0
    if hours <= 72:
        return 0.7
    if hours <= 168:
        return 0.4
    return 0.1


def characteristic_similarity(first: str, second: str) -> float:
    first_tokens = {token for token in first.lower().replace(",", " ").split() if len(token) > 2}
    second_tokens = {token for token in second.lower().replace(",", " ").split() if len(token) > 2}
    if not first_tokens or not second_tokens:
        return 0.0
    overlap = first_tokens & second_tokens
    return len(overlap) / max(len(first_tokens), len(second_tokens))


def score_match(lost: dict[str, Any], found: dict[str, Any]) -> dict[str, Any]:
    """Return a weighted, explainable score; missing images redistribute weight."""
    image_score = hamming_similarity(lost.get("image_hash"), found.get("image_hash"))
    description_score = text_similarity(
        f"{lost['item_name']} {lost['description']} {lost['brand']} {lost['color']}",
        f"{found['item_name']} {found['description']} {found['brand']} {found['color']}",
    )
    location_score = location_similarity(lost["location"], found["location"])
    category_score = 1.0 if lost["category"].lower() == found["category"].lower() else 0.0
    time_score = date_similarity(lost["event_time"], found["event_time"])
    characteristic_score = characteristic_similarity(
        lost["visible_characteristics"], found["visible_characteristics"]
    )

    weights = {
        "image": 0.35,
        "description": 0.25,
        "location": 0.15,
        "category": 0.10,
        "date_time": 0.10,
        "distinguishing": 0.05,
    }
    has_image = bool(lost.get("image_hash") and found.get("image_hash"))
    if not has_image:
        image_weight = weights.pop("image")
        available = sum(weights.values())
        weights = {key: value + image_weight * value / available for key, value in weights.items()}

    raw = {
        "image": image_score,
        "description": description_score,
        "location": location_score,
        "category": category_score,
        "date_time": time_score,
        "distinguishing": characteristic_score,
    }
    score = sum(raw[key] * weights[key] for key in weights) * 100
    if time_score == 0.0:
        score = min(score, 25.0)

    breakdown = {
        key: round(raw[key] * 100, 1)
        for key in raw
        if key in weights
    }
    breakdown["weights"] = {key: round(value * 100, 1) for key, value in weights.items()}
    reasons = []
    if category_score:
        reasons.append("category matches")
    if description_score >= 0.35:
        reasons.append("description and item details are similar")
    if location_score >= 0.85:
        reasons.append("locations are compatible")
    if image_score >= 0.75:
        reasons.append("photographs have a similar visual fingerprint")
    if time_score == 0:
        reasons.append("the found report predates the lost report")
    explanation = (
        "Potential match because " + ", ".join(reasons) + "."
        if reasons
        else "Low-confidence overlap; review manually."
    )
    return {"score": round(score, 1), "breakdown": breakdown, "explanation": explanation}


def match_label(score: float) -> str:
    if score >= 80:
        return "High Match"
    if score >= 60:
        return "Medium Match"
    return "Low Match"


def make_fingerprint(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "item": report["item_name"],
        "category": report["category"],
        "color": report["color"],
        "brand": report["brand"],
        "visible_characteristics": report["visible_characteristics"],
        "image": report.get("image_hash") or "not provided",
    }

