"""The app catalogue. Icons are tiny SVGs built here, so there are no asset files.

To add an app, append one App(...) line to CATALOG and (optionally) place its id
in DEFAULT_LAYOUT.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class App:
    id: str
    name: str
    top: str                 # gradient colours
    bottom: str
    art: str                 # SVG shapes on a 100x100 canvas
    badge: int = 0
    system: bool = False     # system apps can be removed from home, not deleted
    actions: tuple = ()      # quick actions shown in the long-press menu

    def svg(self) -> str:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 100 100">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{self.top}"/><stop offset="1" stop-color="{self.bottom}"/>'
            '</linearGradient></defs>'
            '<rect width="100" height="100" rx="24" fill="url(#g)"/>'
            f'{self.art}</svg>'
        )


W = 'fill="#fff"'
S = 'fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
D = 'fill="none" stroke="#333" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"'

CATALOG = [
    App("phone", "Phone", "#6ee877", "#1fae3a",
        f'<path {W} d="M30 22l11-2 8 18-8 6c4 9 9 14 18 18l6-8 17 8-2 12c-2 6-9 8-16 6C43 74 27 58 22 38c-2-8 1-14 8-16z"/>',
        badge=2, system=True, actions=("Call favourite", "Recent calls")),
    App("messages", "Messages", "#7df08a", "#22b83f",
        f'<path {W} d="M50 22c19 0 32 11 32 26S69 74 50 74c-4 0-8-.5-11-1.5L22 80l6-14c-6-5-10-11-10-18 0-15 13-26 32-26z"/>',
        badge=5, system=True, actions=("New message", "Search messages")),
    App("browser", "Browser", "#4fb8ff", "#1565d8",
        f'<circle cx="50" cy="50" r="30" {S}/><path fill="#ff5a4f" d="M68 32L55 55 45 45z"/><path {W} d="M32 68l13-23 10 10z"/>',
        system=True, actions=("New tab", "Private tab")),
    App("music", "Music", "#ff6b81", "#e0245e",
        f'<path {W} d="M40 28l36-8v45a11 9 0 1 1-7-8V35l-22 5v33a11 9 0 1 1-7-8z"/>',
        actions=("Play", "Search")),
    App("camera", "Camera", "#d9dde3", "#8d949e",
        '<path fill="#222" d="M22 34h14l6-9h16l6 9h14q6 0 6 6v30q0 6-6 6H22q-6 0-6-6V40q0-6 6-6z"/>'
        '<circle cx="50" cy="54" r="15" fill="#666" stroke="#ddd" stroke-width="4"/>',
        system=True, actions=("Take photo", "Record video", "Selfie")),
    App("photos", "Photos", "#ffffff", "#ececf2",
        '<g opacity=".85"><circle cx="50" cy="30" r="14" fill="#ff9f0a"/><circle cx="69" cy="42" r="14" fill="#ffd60a"/>'
        '<circle cx="65" cy="65" r="14" fill="#32d74b"/><circle cx="50" cy="70" r="14" fill="#64d2ff"/>'
        '<circle cx="33" cy="62" r="14" fill="#5e5ce6"/><circle cx="32" cy="40" r="14" fill="#ff375f"/></g>',
        actions=("Recent", "Favourites")),
    App("calendar", "Calendar", "#ffffff", "#f0f0f0",
        '<path fill="#ff3b30" d="M0 24Q0 0 24 0h52q24 0 24 24v8H0z"/>'
        + "".join(f'<rect x="{x}" y="{y}" width="12" height="10" rx="3" fill="{"#ff3b30" if (x, y) == (44, 60) else "#555"}"/>'
                  for x in (20, 44, 68) for y in (44, 60, 76)),
        actions=("New event",)),
    App("clock", "Clock", "#3a3a3c", "#0b0b0c",
        f'<circle cx="50" cy="50" r="34" {W}/><path {D} d="M50 28v22l15 9"/>',
        system=True, actions=("New alarm", "Start timer", "Stopwatch")),
    App("maps", "Maps", "#bdeaa5", "#7cc4f0",
        '<path stroke="#fff" stroke-width="12" fill="none" d="M-5 78L40 52 62 66 105 30"/>'
        '<path fill="#ff453a" d="M52 16c11 0 19 8 19 18 0 13-19 32-19 32S33 47 33 34c0-10 8-18 19-18z"/><circle cx="52" cy="34" r="7" fill="#fff"/>',
        actions=("Directions home", "Search nearby")),
    App("weather", "Weather", "#57c2ff", "#1a6fd1",
        f'<circle cx="37" cy="37" r="17" fill="#ffd60a"/><path {W} d="M36 76a14 14 0 0 1 2-28 20 20 0 0 1 37 4 12 12 0 0 1-1 24z"/>'),
    App("notes", "Notes", "#ffffff", "#f4f1e4",
        '<path fill="#ffcc00" d="M0 24Q0 0 24 0h52q24 0 24 24v4H0z"/><path stroke="#999" stroke-width="5" d="M20 47h60M20 62h60M20 77h40"/>',
        actions=("New note", "New checklist")),
    App("reminders", "Reminders", "#ffffff", "#eeeeee",
        '<circle cx="28" cy="28" r="8" fill="#0a84ff"/><circle cx="28" cy="50" r="8" fill="#ff453a"/><circle cx="28" cy="72" r="8" fill="#ff9f0a"/>'
        '<path stroke="#777" stroke-width="6" stroke-linecap="round" d="M45 28h33M45 50h33M45 72h33"/>',
        badge=1),
    App("settings", "Settings", "#b9bec6", "#5b616b",
        f'<circle cx="50" cy="50" r="25" {S}/><circle cx="50" cy="50" r="9" {W}/>'
        + f'<path {S} d="M50 17v8M50 75v8M17 50h8M75 50h8M27 27l6 6M67 67l6 6M73 27l-6 6M33 67l-6 6"/>',
        system=True, actions=("Wi-Fi", "Bluetooth", "Battery")),
    App("mail", "Mail", "#5ac8fa", "#0a6cff",
        f'<rect x="18" y="29" width="64" height="44" rx="7" {W}/><path stroke="#3a8ee6" stroke-width="5" fill="none" d="M20 33l30 24 30-24"/>',
        badge=12, actions=("New mail", "Search")),
    App("files", "Files", "#ffffff", "#e8eef7",
        '<path fill="#2f9bff" d="M18 28h23l7 8h34q4 0 4 4v32q0 5-5 5H19q-5 0-5-5V32q0-4 4-4z"/>'),
    App("calculator", "Calculator", "#4a4a4d", "#1c1c1e",
        "".join(f'<circle cx="{x}" cy="{y}" r="9" fill="{"#ff9f0a" if x == 74 else "#d4d4d8"}"/>'
                for x in (26, 50, 74) for y in (26, 50, 74))),
    App("wallet", "Wallet", "#3b3b3f", "#141416",
        '<rect x="20" y="22" width="60" height="30" rx="6" fill="#ff9f0a"/><rect x="20" y="33" width="60" height="30" rx="6" fill="#32d74b"/>'
        '<rect x="20" y="44" width="60" height="34" rx="6" fill="#0a84ff"/>'),
    App("health", "Health", "#ffffff", "#f1f1f4",
        '<path fill="#ff375f" d="M50 77C10 52 18 24 37 24c7 0 11 4 13 8 2-4 6-8 13-8 19 0 27 28-13 53z"/>'),
    App("podcasts", "Podcasts", "#c56cf0", "#7a22c9",
        f'<circle cx="50" cy="42" r="9" {W}/><path {S} d="M32 63a25 25 0 1 1 36 0M50 60v18"/>'),
    App("videos", "Videos", "#2c2c2e", "#000000",
        f'<rect x="17" y="26" width="66" height="48" rx="10" {S}/><path {W} d="M43 39l19 11-19 11z"/>'),
    App("books", "Books", "#ffb340", "#f27a00",
        f'<path {W} d="M18 28q17-7 30 2v46q-13-9-30-2zM52 30q13-9 30-2v46q-17-7-30 2z"/>'),
    App("store", "Store", "#3ec6ff", "#1670f0",
        f'<path {S} d="M24 38h52l-5 40H29zM38 40v-7a12 12 0 0 1 24 0v7"/>', badge=3, system=True,
        actions=("Updates", "Search")),
    App("contacts", "Contacts", "#c9c2b8", "#8f877b",
        f'<circle cx="50" cy="37" r="15" {W}/><path {W} d="M21 80c2-18 14-25 29-25s27 7 29 25z"/>'),
    App("games", "Arcade", "#ff7a59", "#d92d6b",
        f'<path {W} d="M31 34h38c15 0 21 38 9 40-8 1-11-12-19-12H41c-8 0-11 13-19 12-12-2-6-40 9-40z"/>'
        '<path stroke="#d92d6b" stroke-width="5" d="M33 43v14M26 50h14"/><circle cx="65" cy="46" r="4" fill="#d92d6b"/><circle cx="73" cy="53" r="4" fill="#d92d6b"/>'),
]

APPS = {a.id: a for a in CATALOG}

DEFAULT_LAYOUT = {
    "dock": ["phone", "messages", "browser", "music"],
    "pages": [
        ["camera", "photos", "calendar", "clock", "maps", "weather", "notes", "reminders",
         "settings", "mail", "f1", "store", "health", "wallet"],
        ["books", "videos", "podcasts", "games"],
    ],
    "folders": {"f1": {"name": "Utilities", "items": ["files", "calculator", "contacts"]}},
    "deleted": [],
}
