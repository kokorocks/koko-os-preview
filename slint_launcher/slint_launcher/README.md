# Slint Home Screen
& "C:\Users\Kids Laptop\AppData\Local\Programs\Python\Python314\python.exe" "main.py"

A phone-style home screen written in Python with [Slint](https://slint.dev).

## Run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt  # needs Python 3.12 or newer
python main.py                   # python main.py --reset  restores the default layout
```

The window is 390 x 800. If that is too tall for your screen, set `SLINT_SCALE_FACTOR=0.8`.

## Controls (mouse or touch)

| Do this | Result |
|---|---|
| Click an icon | Opens a demo app; click the bottom bar to go home |
| Press and hold an icon | Menu: quick actions, edit, remove, delete |
| Hold, then move | Picks the icon up; the others slide out of the way |
| Drop on the middle of another app | Makes a folder (or adds to one) |
| Hold at the left or right screen edge | Turns the page, or adds a new one |
| Drag to **Remove** / **Delete** at the top | Takes it off the home screen / uninstalls it |
| Hold empty wallpaper | Edit (jiggle) mode: minus badges, Wallpaper, Reset, Done |
| Open a folder, click its name | Rename it |
| Drag an icon outside an open folder | Moves it back to the home screen |
| Swipe or scroll sideways | Changes page; past the last one is the App Library |
| Swipe down, or click **Search** | Search apps |

Removed apps stay in the App Library (hold one and choose *Add to Home Screen*, or
click its green +). Deleted apps come back with **Reset**. System apps cannot be deleted.
The layout is saved to `layout.json`.

## Project layout

```
main.py                 entry point
launcher/apps.py        app catalogue, generated icons, default layout
launcher/model.py       pages, dock, folders, overflow, save/load
launcher/controller.py  gestures, drag and drop, menus, screen geometry
launcher/view.py        connects the controller to Slint
ui/*.slint              drawing and animation
tests/                  python -m unittest discover -s tests -t .
```

The UI sends raw pointer events to Python, which does all hit-testing, so most
behaviour can be tested without opening a window. Timings (long press, how long
before icons move aside, and so on) are constants at the top of `controller.py`.

## Limits

No widgets, landscape mode or launching of real programs. Each page is a 4 x 5 grid
that fills from the top left, the dock holds 4 and a folder holds 16.
A folder with one app left turns back into a plain icon.
