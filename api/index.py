"""Vercel-compatible ASGI entrypoint for the Lost & Found Detective AI."""

from __future__ import annotations

import os
from tempfile import gettempdir

os.environ.setdefault(
    "LOST_FOUND_DB_PATH", os.path.join(gettempdir(), "lost_found.db")
)

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from database import dashboard_stats
from sample_data import seed_demo


app = FastAPI(title="Lost & Found Detective AI")
application = app


@app.on_event("startup")
def prepare_demo_database() -> None:
    seed_demo()


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    stats = dashboard_stats()
    return f"""
    <!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Lost & Found Detective AI</title>
        <style>
          body {{ margin:0; font-family:Arial,sans-serif; color:#f4f7ff;
            background:linear-gradient(145deg,#070a1f,#11143a,#080b20); }}
          main {{ max-width:980px; margin:auto; padding:64px 24px; }}
          .hero {{ padding:42px; border-radius:24px;
            background:linear-gradient(120deg,#6d28d9,#1d4ed8,#0ea5e9); }}
          h1 {{ font-size:clamp(2.2rem,6vw,4.2rem); margin:0 0 12px; }}
          p {{ font-size:1.1rem; line-height:1.6; }}
          .stats {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:16px; margin-top:24px; }}
          .card {{ background:#121735; border:1px solid #292f61; border-radius:18px; padding:20px; }}
          .card strong {{ display:block; font-size:2rem; color:#a5b4fc; }}
          code {{ background:#070a1f; padding:3px 7px; border-radius:6px; }}
        </style>
      </head>
      <body>
        <main>
          <section class="hero">
            <h1>Lost Something? Let AI Help You Find It.</h1>
            <p>Your intelligent digital detective for finding and safely recovering lost belongings.</p>
          </section>
          <section class="stats">
            <div class="card"><strong>{stats["lost"]}</strong>Lost reports</div>
            <div class="card"><strong>{stats["found"]}</strong>Found reports</div>
            <div class="card"><strong>{stats["matches"]}</strong>Potential matches</div>
            <div class="card"><strong>{stats["recovered"]}</strong>Recovered items</div>
          </section>
          <p>Run the complete interactive workflow locally with:</p>
          <p><code>streamlit run streamlit_app.py</code></p>
        </main>
      </body>
    </html>
    """


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/stats")
def stats() -> dict[str, int]:
    return dashboard_stats()

