#!/usr/bin/env python3
r"""& "C:\Users\Kids Laptop\AppData\Local\Programs\Python\Python314\python.exe" "main.py"""
"""Run the home screen:  python main.py  [--reset]"""
import sys
from pathlib import Path

from launcher.view import App

SAVE = Path(__file__).resolve().parent / "layout.json"

if __name__ == "__main__":
    if "--reset" in sys.argv:
        SAVE.unlink(missing_ok=True)
    App(SAVE).run()
