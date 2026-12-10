"""Privacy-preserving ownership verification."""

from __future__ import annotations

import difflib
from typing import Any


MAX_ATTEMPTS = 3


def build_questions(confidential: dict[str, str]) -> list[dict[str, str]]:
    questions = []
    for key, answer in confidential.items():
        label = key.replace("_", " ").capitalize()
        questions.append({"key": key, "question": f"What is the {label}?", "answer": answer})
    return questions


def normalize(value: str) -> str:
    return " ".join(value.lower().strip().split())


def answer_similarity(expected: str, actual: str) -> float:
    expected_text = normalize(expected)
    actual_text = normalize(actual)
    if not expected_text or not actual_text:
        return 0.0
    if expected_text == actual_text:
        return 1.0
    return difflib.SequenceMatcher(None, expected_text, actual_text).ratio()


def evaluate_answers(
    confidential: dict[str, str], answers: dict[str, str]
) -> dict[str, Any]:
    if not confidential:
        return {"score": 0.0, "result": "disputed", "details": []}
    details = []
    for key, expected in confidential.items():
        score = answer_similarity(expected, answers.get(key, ""))
        details.append({"key": key, "score": round(score * 100, 1)})
    average = sum(item["score"] for item in details) / len(details)
    if average >= 80:
        result = "verified"
    elif average >= 50:
        result = "disputed"
    else:
        result = "rejected"
    return {"score": round(average, 1), "result": result, "details": details}

