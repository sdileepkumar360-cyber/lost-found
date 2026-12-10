"""Streamlit interface for The Lost & Found Detective AI."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from agents import DetectiveOrchestrator
from database import (
    approve_recovery,
    complete_recovery,
    dashboard_stats,
    get_agent_logs,
    get_matches,
    get_notifications,
    get_report,
    get_reports,
    get_users,
    insert_report,
)
from matching import match_label, score_match
from recovery import make_qr_image, validate_code
from sample_data import seed_demo
from verification import build_questions


UPLOAD_DIR = Path(__file__).with_name("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

st.set_page_config(
    page_title="Lost & Found Detective AI",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: linear-gradient(145deg,#070a1f 0%,#11143a 55%,#080b20 100%); }
    [data-testid="stSidebar"] { background:#0b1028; border-right:1px solid #262b55; }
    h1,h2,h3,p,label,.stMarkdown { color:#f4f7ff; }
    .hero { padding:2.2rem;border-radius:24px;
      background:linear-gradient(120deg,#6d28d9 0%,#1d4ed8 55%,#0ea5e9 100%);
      box-shadow:0 18px 50px rgba(79,70,229,.28); }
    .hero h1 { font-size:3rem; margin-bottom:.35rem; }
    .hero p { font-size:1.15rem; opacity:.92; }
    .metric-card,.panel { background:#121735;border:1px solid #292f61;border-radius:18px;
      padding:1.2rem;box-shadow:0 10px 30px rgba(0,0,0,.18); }
    .badge { display:inline-block;padding:.25rem .65rem;border-radius:999px;font-weight:700;
      background:#22306d;color:#c7d2fe; }
    .high { background:#064e3b;color:#6ee7b7; } .medium { background:#713f12;color:#fde68a; }
    .low { background:#7f1d1d;color:#fecaca; }
    div.stButton > button { border-radius:12px;font-weight:700;border:1px solid #4f46e5; }
    </style>
    """,
    unsafe_allow_html=True,
)

seed_demo()
orchestrator = DetectiveOrchestrator()


def save_upload(uploaded_file) -> tuple[str, bytes]:
    if uploaded_file.size > 5 * 1024 * 1024:
        raise ValueError("Image must be smaller than 5 MB.")
    if uploaded_file.type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValueError("Only JPG, PNG and WEBP images are accepted.")
    data = uploaded_file.getvalue()
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}_{uploaded_file.name}"
    path.write_bytes(data)
    return str(path), data


def render_report(report: dict, public: bool = True) -> None:
    st.markdown(f"### {report['item_name']}")
    st.caption(
        f"{report['category']} · {report['location']} · "
        f"{datetime.fromisoformat(report['event_time']).strftime('%d %b %Y, %H:%M')}"
    )
    st.write(report["description"])
    chips = [report["color"], report["brand"], report["visible_characteristics"]]
    st.caption(" • ".join(item for item in chips if item))
    if not public:
        st.json(report["confidential_characteristics"], expanded=False)


def report_form(report_type: str) -> None:
    is_lost = report_type == "lost"
    st.subheader("Report a lost item" if is_lost else "Report a found item")
    users = get_users()
    role = "owner" if is_lost else "finder"
    candidates = [u for u in users if u["role"] == role]
    user_id = st.selectbox(
        "Demo user",
        candidates,
        format_func=lambda user: user["name"],
        key=f"{report_type}_user",
    )["id"]
    with st.form(f"{report_type}_form"):
        item_name = st.text_input("Item name", placeholder="Black leather wallet")
        category = st.selectbox(
            "Category",
            ["Wallet", "Electronics", "Watch", "ID Card", "Backpack", "Bottle", "Keys", "Other"],
        )
        description = st.text_area("Description", placeholder="Distinctive details visible to others")
        location = st.text_input("Where was it lost?" if is_lost else "Where was it found?")
        event_time = st.datetime_input(
            "Date and time", value=datetime.now(), key=f"{report_type}_time"
        )
        brand = st.text_input("Brand")
        color = st.text_input("Color")
        visible = st.text_area("Visible identifying characteristics")
        confidential_text = st.text_area(
            "Confidential ownership details",
            help="Stored separately and never shown publicly.",
            placeholder="Inner lining: dark green\nSticker: tiny mountain sticker",
        )
        custody = ""
        if not is_lost:
            custody = st.text_input("Current custody location", placeholder="Campus Security Desk")
        upload = st.file_uploader(
            "Photograph (optional)", type=["jpg", "jpeg", "png", "webp"]
        )
        submitted = st.form_submit_button("Submit and start AI investigation")

    if not submitted:
        return
    if not all([item_name.strip(), description.strip(), location.strip()]):
        st.error("Item name, description and location are required.")
        return
    confidential = {}
    for line in confidential_text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            confidential[re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")] = value.strip()
    try:
        image_path, image_bytes = save_upload(upload) if upload else (None, None)
    except ValueError as error:
        st.error(str(error))
        return
    report_id = insert_report(
        report_type=report_type,
        user_id=user_id,
        item_name=item_name.strip(),
        category=category,
        description=description.strip(),
        location=location.strip(),
        event_time=event_time.isoformat(timespec="minutes"),
        brand=brand.strip(),
        color=color.strip(),
        visible_characteristics=visible.strip(),
        confidential_characteristics=confidential,
        custody_location=custody.strip(),
        image_path=image_path,
    )
    matches = orchestrator.process_report(report_id, image_bytes)
    st.success(f"Report #{report_id} saved. The detective investigated {len(matches)} candidate match(es).")


def page_home() -> None:
    st.markdown(
        """
        <div class="hero">
          <h1>Lost Something? Let AI Help You Find It.</h1>
          <p>Your intelligent digital detective for finding and safely recovering lost belongings.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    c1, c2, c3 = st.columns(3)
    c1.button("Report Lost Item", use_container_width=True, on_click=lambda: set_page("Report Lost"))
    c2.button("Report Found Item", use_container_width=True, on_click=lambda: set_page("Report Found"))
    c3.button("Ask AI Detective", use_container_width=True, on_click=lambda: set_page("AI Detective"))
    stats = dashboard_stats()
    columns = st.columns(5)
    labels = [
        ("Lost reports", stats["lost"]),
        ("Found reports", stats["found"]),
        ("Potential matches", stats["matches"]),
        ("Pending verifications", stats["pending_verifications"]),
        ("Recovered", stats["recovered"]),
    ]
    for column, (label, value) in zip(columns, labels):
        column.markdown(
            f'<div class="metric-card"><h2>{value}</h2><p>{label}</p></div>',
            unsafe_allow_html=True,
        )
    st.write("")
    st.subheader("How the detective works")
    a, b, c, d = st.columns(4)
    for column, title, text in [
        (a, "1 · Analyze", "Vision extracts a visual fingerprint."),
        (b, "2 · Match", "Six explainable factors rank candidates."),
        (c, "3 · Verify", "Private details protect ownership."),
        (d, "4 · Recover", "A one-time QR code confirms handover."),
    ]:
        column.markdown(f'<div class="panel"><h3>{title}</h3><p>{text}</p></div>', unsafe_allow_html=True)


def set_page(page: str) -> None:
    st.session_state.nav = page


def page_matches() -> None:
    st.header("Potential matches")
    matches = get_matches()
    if not matches:
        st.info("No matches yet. Submit a report to start an investigation.")
        return
    for match in matches:
        label = match_label(match["score"])
        css = "high" if match["score"] >= 80 else "medium" if match["score"] >= 60 else "low"
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.markdown(
                f"### {match['lost_item']} ↔ {match['found_item']} "
                f"<span class='badge {css}'>{label} · {match['score']}%</span>",
                unsafe_allow_html=True,
            )
            left.write(match["explanation"])
            right.metric("Similarity", f"{match['score']}%")
            breakdown = match["breakdown"]
            rows = [
                {"Factor": key.replace("_", " ").title(), "Score": value}
                for key, value in breakdown.items()
                if key != "weights"
            ]
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
            if match["status"] == "potential":
                if st.button("Start ownership verification", key=f"verify_{match['id']}"):
                    st.session_state.selected_match = match["id"]
                    set_page("Verification")


def page_verification() -> None:
    st.header("Ownership verification")
    matches = get_matches()
    if not matches:
        st.info("No potential matches available.")
        return
    selected = st.session_state.get("selected_match", matches[0]["id"])
    match = next((m for m in matches if m["id"] == selected), matches[0])
    found = get_report(match["found_report_id"])
    st.caption("Confidential answers are never shown to the claimant.")
    users = [u for u in get_users() if u["role"] == "owner"]
    claimant = st.selectbox("Demo claimant", users, format_func=lambda u: u["name"])
    questions = build_questions(found["confidential_characteristics"])
    if not questions:
        st.warning("This found report has no confidential verification details.")
        return
    with st.form("verification_form"):
        answers = {}
        for question in questions:
            answers[question["key"]] = st.text_input(question["question"])
        submitted = st.form_submit_button("Submit answers")
    if submitted:
        result = orchestrator.verification.submit(
            match["id"], claimant["id"], answers, found["id"]
        )
        if result["result"] == "verified":
            st.success(f"Initial verification passed ({result['score']}%).")
        elif result["result"] == "limit_reached":
            st.error("The three-attempt verification limit was reached.")
        else:
            st.warning(
                f"Result: {result['result']} ({result['score']}%). "
                "The claim is under administrator review."
            )


def page_recovery() -> None:
    st.header("Secure recovery")
    matches = get_matches()
    verified = [m for m in matches if m["status"] in {"verification_pending", "recovery_pending"}]
    if not verified:
        st.info("A claim must pass verification before a recovery request is created.")
        return
    match = st.selectbox(
        "Approved match",
        verified,
        format_func=lambda m: f"{m['lost_item']} — {m['found_item']} ({m['score']}%)",
    )
    location = st.selectbox(
        "Public meeting location",
        ["Library entrance", "Campus Security Desk", "Canteen main gate", "Admin office"],
    )
    if st.button("Create recovery request"):
        recovery_id = orchestrator.recovery.create_request(
            match["id"], match["owner_id"], location
        )
        st.session_state.recovery_id = recovery_id
        st.success("Recovery request created. Await administrator approval.")

    recovery_id = st.session_state.get("recovery_id")
    from database import get_recoveries

    recoveries = get_recoveries()
    if not recoveries:
        return
    recovery = next((r for r in recoveries if r["id"] == recovery_id), recoveries[0])
    st.markdown(f"### Recovery #{recovery['id']} · `{recovery['status']}`")
    if recovery["status"] == "pending":
        admin = next(u for u in get_users() if u["role"] == "admin")
        if st.button("Admin: approve request"):
            approve_recovery(recovery["id"], admin["id"])
            st.success("Approved. The claimant can now receive the QR code.")
            st.rerun()
    elif recovery["status"] == "approved":
        st.image(make_qr_image(recovery["code"]), caption="Show this QR code to the finder")
        st.code(recovery["code"])
        manual = st.text_input("Finder: enter recovery code")
        if st.button("Confirm handover"):
            if validate_code(manual, recovery["code"]):
                if complete_recovery(recovery["id"], manual):
                    st.success("Handover confirmed. Item marked recovered.")
                    st.rerun()
            else:
                st.error("Recovery code does not match.")
    else:
        st.success("This recovery is complete and the code cannot be reused.")


def page_ai_chat() -> None:
    st.header("Ask AI Detective")
    st.caption("Rule-based natural-language extraction works without any API key.")
    query = st.text_area(
        "Describe what you lost",
        placeholder="I lost my black wallet near the college library yesterday evening. It has brown stitching.",
    )
    if st.button("Investigate") and query.strip():
        lower = query.lower()
        categories = ["wallet", "earbuds", "phone", "watch", "id card", "backpack", "bottle", "keys"]
        item = next((c for c in categories if c in lower), "item")
        locations = ["library", "canteen", "computer lab", "auditorium", "sports ground", "bus stop"]
        location = next((loc for loc in locations if loc in lower), "")
        colors = ["black", "white", "blue", "red", "silver", "green"]
        color = next((c for c in colors if c in lower), "")
        lost = {
            "item_name": item,
            "description": query,
            "brand": "",
            "color": color,
            "location": location or "unknown",
            "category": item.title(),
            "event_time": datetime.now().isoformat(timespec="minutes"),
            "visible_characteristics": query,
            "image_hash": None,
        }
        candidates = []
        for found in get_reports("found"):
            result = score_match(lost, found)
            if result["score"] >= 35:
                candidates.append((result["score"], found, result))
        if not candidates:
            st.info("No suitable item found. Save this description as a report to receive future notifications.")
            return
        for score, found, result in sorted(candidates, reverse=True, key=lambda row: row[0]):
            st.markdown(f"### {found['item_name']} · {score}%")
            st.write(result["explanation"])
            render_report(found)


def page_dashboard() -> None:
    st.header("Campus hotspot dashboard")
    reports = get_reports()
    if not reports:
        st.info("No report data.")
        return
    df = pd.DataFrame(reports)
    left, right = st.columns(2)
    category_counts = df["category"].value_counts().reset_index()
    category_counts.columns = ["Category", "Reports"]
    left.plotly_chart(px.bar(category_counts, x="Category", y="Reports", title="Frequently lost/found categories"), use_container_width=True)
    location_counts = df["location"].value_counts().reset_index()
    location_counts.columns = ["Location", "Reports"]
    right.plotly_chart(px.bar(location_counts, x="Location", y="Reports", title="Report hotspots"), use_container_width=True)
    st.subheader("All public reports")
    display = df[["id", "report_type", "item_name", "category", "location", "status", "created_at"]]
    st.dataframe(display, hide_index=True, use_container_width=True)


def page_admin() -> None:
    st.header("Administrator dashboard")
    st.caption("Demo-only access. Production systems require authenticated role checks.")
    stats = dashboard_stats()
    columns = st.columns(5)
    for column, label, value in zip(
        columns,
        ["Lost", "Found", "Matches", "Pending", "Recovered"],
        [
            stats["lost"],
            stats["found"],
            stats["matches"],
            stats["pending_verifications"],
            stats["recovered"],
        ],
    ):
        column.metric(label, value)
    st.subheader("Disputed and pending claims")
    for match in get_matches():
        if match["status"] in {"disputed", "verification_pending", "recovery_pending"}:
            with st.container(border=True):
                st.write(f"Match #{match['id']} · {match['lost_item']} · {match['status']}")
                st.write(match["explanation"])
    st.subheader("Agent activity")
    st.dataframe(pd.DataFrame(get_agent_logs(30)), hide_index=True, use_container_width=True)


def page_notifications() -> None:
    st.header("Notifications")
    users = get_users()
    user = st.selectbox("Demo user", users, format_func=lambda u: u["name"])
    notifications = get_notifications(user["id"])
    if not notifications:
        st.info("No notifications.")
    for notification in notifications:
        st.markdown(
            f"<div class='panel'><b>{notification['title']}</b><p>{notification['message']}</p><small>{notification['created_at']}</small></div>",
            unsafe_allow_html=True,
        )


def page_demo() -> None:
    st.header("Three-minute demonstration")
    st.markdown(
        """
        1. Open **Potential Matches** and show the wallet match.
        2. Open **Verification**; submit the genuine answers below.
        3. Open **Secure Recovery**, create and approve the request.
        4. Enter the displayed code to complete the handover.
        5. Show the updated dashboard and agent log.
        """
    )
    st.code(
        "Inner lining color: dark green\n"
        "Inside sticker: tiny mountain sticker\n"
        "Engraved initials: A.K.",
        language="text",
    )
    st.warning(
        "The incorrect claimant should enter mismatched answers. "
        "The system marks the case disputed and sends it to the administrator."
    )


with st.sidebar:
    st.markdown("## 🔎 Detective AI")
    st.caption("Find. Verify. Reunite.")
    page = st.radio(
        "Navigate",
        [
            "Home",
            "Report Lost",
            "Report Found",
            "AI Detective",
            "Potential Matches",
            "Verification",
            "Secure Recovery",
            "Notifications",
            "Analytics",
            "Admin",
            "Demo Guide",
        ],
        index=0,
        key="nav",
    )
    st.caption("Demo accounts: owner, finder and administrator.")

if page == "Home":
    page_home()
elif page == "Report Lost":
    report_form("lost")
elif page == "Report Found":
    report_form("found")
elif page == "AI Detective":
    page_ai_chat()
elif page == "Potential Matches":
    page_matches()
elif page == "Verification":
    page_verification()
elif page == "Secure Recovery":
    page_recovery()
elif page == "Notifications":
    page_notifications()
elif page == "Analytics":
    page_dashboard()
elif page == "Admin":
    page_admin()
elif page == "Demo Guide":
    page_demo()
