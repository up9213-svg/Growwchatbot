"""Vercel FastAPI entrypoint.

Vercel looks for an ``app`` object at the repository root. The application
itself remains in ``backend/app/main.py`` so local demos and tests are unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402

__all__ = ["app"]
