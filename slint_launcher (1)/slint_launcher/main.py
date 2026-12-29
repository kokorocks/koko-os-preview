#!/usr/bin/env python3
"""Run the launcher:  python main.py  [--reset]"""
import sys
from pathlib import Path

try:
    from launcher.view import App
except ModuleNotFoundError as error:
    sys.exit(f"Missing package '{error.name}'. Run:  python -m pip install -r requirements.txt")

SAVE = Path(__file__).resolve().parent / "layout.json"

if __name__ == "__main__":
    if "--reset" in sys.argv:
        SAVE.unlink(missing_ok=True)
    App(SAVE).run()
