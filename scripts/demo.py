#!/usr/bin/env python
"""Phase 7 — one-command demo: build the UI, then serve UI + API on one port.

Usage (from the repo root):
    .\\.venv\\Scripts\\python.exe scripts\\demo.py
    .\\.venv\\Scripts\\python.exe scripts\\demo.py --skip-build --port 8080
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = PROJECT_ROOT / "frontend"
DIST = FRONTEND / "dist"


def build_frontend() -> None:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise SystemExit("npm was not found on PATH; install Node.js 20+ and retry.")
    print("Building frontend (npm run build) ...", flush=True)
    subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true", help="Reuse the existing frontend/dist")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.skip_build:
        if not DIST.is_dir():
            raise SystemExit("frontend/dist does not exist; run without --skip-build first.")
        print("Reusing existing frontend/dist.", flush=True)
    else:
        build_frontend()

    sys.path.insert(0, str(PROJECT_ROOT / "backend"))
    import uvicorn  # noqa: PLC0415 - only needed after the build step

    print(
        f"\nDemo ready: http://{args.host}:{args.port}\n"
        f"API docs:   http://{args.host}:{args.port}/docs\n"
        "Press Ctrl+C to stop.\n",
        flush=True,
    )
    uvicorn.run("app.main:app", host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
