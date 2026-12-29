# Koko OS launcher

An Android-style phone home screen written in Python and Slint.

## Run it

On Windows:

    py -m pip install -r requirements.txt
    py main.py

On macOS or Linux, use `python3` instead of `py`.

Install the requirements again even if you had the old version working: `pillow` is new.
`py main.py --reset` starts from a fresh home screen.

## Gestures (click and drag with a mouse)

| Do this | What happens |
|---|---|
| Swipe left or right | Change page |
| Swipe up | App drawer (with search) |
| Swipe down | Notifications and quick settings |
| Hold an app (or right-click) | Menu |
| Hold, then drag | Move it |
| Drag onto the middle of an app | Make a folder |
| Drag beside an app | It moves out of the way |
| Drag to the left or right edge | Go to the next page |
| Drag to the top | Remove or Uninstall |
| Hold empty space | Wallpaper, widgets, app names, reset |
| Swipe up from the bottom bar | Go home |
| Swipe up from the bottom bar and pause | Recent apps |
| Swipe sideways on the bottom bar | Switch between recent apps |
| Swipe in from the left or right edge | Back |
| Swipe a notification sideways | Dismiss it |
| Tap a stacked notification | Expand it |

Esc is Back, and the arrow keys change pages.

## What is pretend

Apps, weather, notifications and music are placeholders. No audio plays.
The icons are [Phosphor](https://phosphoricons.com) (MIT licence).

## Where things are

| File | Contents |
|---|---|
| `launcher/apps.py` | Apps, widgets, notifications, starting layout |
| `launcher/controller.py` | Gestures |
| `launcher/model.py` | Grid, dock and folders |
| `launcher/motion.py` | Spring animation |
| `ui/` | How it looks |

Tests: `py -m unittest`
