"""Synthetic hackathon demo data."""

from __future__ import annotations

from database import (
    DB_PATH,
    add_notification,
    init_db,
    insert_match,
    insert_report,
    insert_user,
    get_users,
)
from matching import score_match


def seed_demo(db_path=DB_PATH, force: bool = False) -> None:
    init_db(db_path)
    users = get_users(db_path)
    if users and not force:
        return
    if force:
        import sqlite3

        with sqlite3.connect(db_path) as db:
            for table in (
                "agent_logs",
                "notifications",
                "recoveries",
                "verification_attempts",
                "matches",
                "reports",
                "users",
            ):
                db.execute(f"DELETE FROM {table}")

    owner = insert_user("Aarav (Owner)", "owner", db_path)
    finder = insert_user("Meera (Finder)", "finder", db_path)
    admin = insert_user("Campus Admin", "admin", db_path)

    lost_wallet = insert_report(
        report_type="lost",
        user_id=owner,
        item_name="Black leather wallet",
        category="Wallet",
        description="Slim black leather wallet with brown stitching.",
        location="College Library",
        event_time="2026-12-10T17:30",
        brand="Urban",
        color="Black",
        visible_characteristics="brown stitching, silver zipper, rectangular",
        confidential_characteristics={
            "inner_lining_color": "dark green",
            "inside_sticker": "tiny mountain sticker",
            "engraved_initials": "A.K.",
        },
        db_path=db_path,
    )
    found_wallet = insert_report(
        report_type="found",
        user_id=finder,
        item_name="Black leather wallet",
        category="Wallet",
        description="A black leather wallet found near the library reading area.",
        location="Library",
        event_time="2026-12-10T18:10",
        brand="Urban",
        color="Black",
        visible_characteristics="brown stitching, silver zipper",
        confidential_characteristics={
            "inner_lining_color": "dark green",
            "inside_sticker": "tiny mountain sticker",
            "engraved_initials": "A.K.",
        },
        custody_location="Campus Security Desk",
        db_path=db_path,
    )
    insert_report(
        report_type="found",
        user_id=finder,
        item_name="Black wallet",
        category="Wallet",
        description="Black wallet found at the canteen.",
        location="Canteen",
        event_time="2026-12-10T19:00",
        color="Black",
        visible_characteristics="plain black, no stitching",
        custody_location="Canteen counter",
        db_path=db_path,
    )
    insert_report(
        report_type="lost",
        user_id=owner,
        item_name="Wireless earbuds",
        category="Electronics",
        description="White wireless earbuds in a small charging case.",
        location="Computer Laboratory",
        event_time="2026-12-09T14:00",
        brand="SoundPro",
        color="White",
        visible_characteristics="small blue dot on case",
        confidential_characteristics={"case_serial_suffix": "X7P2"},
        db_path=db_path,
    )
    insert_report(
        report_type="found",
        user_id=finder,
        item_name="Wireless earbuds",
        category="Electronics",
        description="White earbuds found beside a computer.",
        location="Computer Lab",
        event_time="2026-12-09T14:45",
        brand="SoundPro",
        color="White",
        visible_characteristics="blue dot on charging case",
        confidential_characteristics={"case_serial_suffix": "X7P2"},
        custody_location="Computer Lab attendant",
        db_path=db_path,
    )
    insert_report(
        report_type="lost",
        user_id=owner,
        item_name="Silver wrist watch",
        category="Watch",
        description="Silver watch with a scratched bezel.",
        location="Sports Ground",
        event_time="2026-12-08T09:15",
        brand="Timex",
        color="Silver",
        visible_characteristics="scratched bezel, black strap",
        confidential_characteristics={"back_engravings": "To A from M"},
        db_path=db_path,
    )
    insert_report(
        report_type="found",
        user_id=finder,
        item_name="College ID card",
        category="ID Card",
        description="Student ID card found near the auditorium.",
        location="Auditorium",
        event_time="2026-12-08T12:00",
        color="Blue",
        visible_characteristics="blue lanyard",
        custody_location="Auditorium office",
        db_path=db_path,
    )
    result = score_match(
        {
            "item_name": "Black leather wallet",
            "description": "Slim black leather wallet with brown stitching.",
            "brand": "Urban",
            "color": "Black",
            "location": "College Library",
            "category": "Wallet",
            "event_time": "2026-12-10T17:30",
            "visible_characteristics": "brown stitching, silver zipper, rectangular",
            "image_hash": None,
        },
        {
            "item_name": "Black leather wallet",
            "description": "A black leather wallet found near the library reading area.",
            "brand": "Urban",
            "color": "Black",
            "location": "Library",
            "category": "Wallet",
            "event_time": "2026-12-10T18:10",
            "visible_characteristics": "brown stitching, silver zipper",
            "image_hash": None,
        },
    )
    insert_match(
        lost_wallet,
        found_wallet,
        result["score"],
        result["breakdown"],
        result["explanation"],
        db_path,
    )
    add_notification(
        owner,
        "Demo match ready",
        "A similar wallet was found near the library.",
        db_path,
    )
    return {"owner": owner, "finder": finder, "admin": admin}
