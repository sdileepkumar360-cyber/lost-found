"""Specialized agents and the detective orchestrator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from database import (
    add_agent_log,
    add_notification,
    count_verification_attempts,
    get_report,
    get_reports,
    insert_match,
    insert_recovery,
    insert_verification,
    update_match_status,
    update_report_fingerprint,
)
from matching import analyze_image, make_fingerprint, score_match
from recovery import generate_recovery_code
from verification import MAX_ATTEMPTS, evaluate_answers


class VisionDetectiveAgent:
    name = "Vision Detective"

    def analyze(self, image_bytes: bytes | None, report: dict[str, Any]) -> dict[str, Any]:
        analysis = analyze_image(image_bytes) if image_bytes else {}
        report["image_hash"] = analysis.get("image_hash")
        report["fingerprint"] = make_fingerprint(report)
        update_report_fingerprint(
            report["id"], report["image_hash"], report["fingerprint"]
        )
        add_agent_log(
            self.name,
            "Analyzed item fingerprint",
            "Photograph analyzed"
            if image_bytes
            else "No photograph supplied; text fingerprint retained",
        )
        return analysis


class SmartMatchingAgent:
    name = "Smart Matching"

    def find_matches(self, report_id: int) -> list[dict[str, Any]]:
        report = get_report(report_id)
        if not report:
            return []
        opposite = "found" if report["report_type"] == "lost" else "lost"
        candidates = get_reports(opposite)
        results = []
        for candidate in candidates:
            lost = report if report["report_type"] == "lost" else candidate
            found = candidate if report["report_type"] == "lost" else report
            result = score_match(lost, found)
            if result["score"] >= 40:
                match_id = insert_match(
                    lost["id"],
                    found["id"],
                    result["score"],
                    result["breakdown"],
                    result["explanation"],
                )
                results.append({"match_id": match_id, **result})
                add_notification(
                    lost["user_id"],
                    "Potential match found",
                    f"{found['item_name']} may match your report ({result['score']}%).",
                )
        add_agent_log(
            self.name,
            "Compared reports",
            f"Evaluated {len(candidates)} candidates and retained {len(results)} matches.",
        )
        return sorted(results, key=lambda item: item["score"], reverse=True)


class OwnershipVerificationAgent:
    name = "Ownership Verification"

    def submit(
        self,
        match_id: int,
        claimant_id: int,
        answers: dict[str, str],
        found_report_id: int,
    ) -> dict[str, Any]:
        attempts = count_verification_attempts(match_id, claimant_id)
        if attempts >= MAX_ATTEMPTS:
            return {"result": "limit_reached", "score": 0.0}
        found = get_report(found_report_id)
        confidential = found["confidential_characteristics"] if found else {}
        evaluation = evaluate_answers(confidential, answers)
        insert_verification(
            match_id,
            claimant_id,
            answers,
            evaluation["score"],
            evaluation["result"],
        )
        if evaluation["result"] == "verified":
            update_match_status(match_id, "verification_pending")
            add_notification(
                claimant_id,
                "Verification passed",
                "Your answers passed the initial check. Recovery approval is pending.",
            )
        else:
            update_match_status(match_id, "disputed")
            add_notification(
                claimant_id,
                "Verification needs review",
                "The answers were uncertain or mismatched and were sent for review.",
            )
        add_agent_log(
            self.name,
            "Evaluated ownership answers",
            f"Result: {evaluation['result']}; score: {evaluation['score']}%.",
        )
        return evaluation


class NotificationAgent:
    name = "Notification"

    def notify(self, user_id: int, title: str, message: str) -> None:
        add_notification(user_id, title, message)
        add_agent_log(self.name, "Sent notification", title)


class RecoveryCoordinationAgent:
    name = "Recovery Coordination"

    def create_request(
        self, match_id: int, claimant_id: int, meeting_location: str
    ) -> int:
        code = generate_recovery_code()
        recovery_id = insert_recovery(
            match_id, claimant_id, code, meeting_location
        )
        update_match_status(match_id, "recovery_pending")
        add_agent_log(
            self.name,
            "Created recovery request",
            f"Public handover location: {meeting_location}.",
        )
        return recovery_id


class DetectiveOrchestrator:
    def __init__(self) -> None:
        self.vision = VisionDetectiveAgent()
        self.matching = SmartMatchingAgent()
        self.verification = OwnershipVerificationAgent()
        self.notifications = NotificationAgent()
        self.recovery = RecoveryCoordinationAgent()

    def process_report(
        self, report_id: int, image_bytes: bytes | None
    ) -> list[dict[str, Any]]:
        report = get_report(report_id)
        if not report:
            return []
        self.vision.analyze(image_bytes, report)
        add_agent_log(
            "Detective Orchestrator",
            "Started investigation",
            f"Report #{report_id} entered the matching workflow.",
        )
        return self.matching.find_matches(report_id)

