"""Recovery codes and QR handover workflow."""

from __future__ import annotations

import io
import secrets
from typing import Any

import qrcode


def generate_recovery_code() -> str:
    return f"LFA-{secrets.token_hex(3).upper()}"


def make_qr_image(code: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(code)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0b1026", back_color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def validate_code(provided: str, expected: str) -> bool:
    return bool(provided.strip()) and secrets.compare_digest(
        provided.strip().upper(), expected.upper()
    )

