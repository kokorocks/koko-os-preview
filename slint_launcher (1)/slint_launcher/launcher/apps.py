"""Apps, widgets, demo notifications and the default home screen.

Icons are Phosphor Icons (MIT) in assets/icons. To add an app, drop its SVG
there and append one App(...) line.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class App:
    id: str
    name: str
    icon: str                     # file in assets/icons, without .svg
    color: str = "#3c4048"        # used by notifications and the app screen
    system: bool = False          # cannot be uninstalled
    shortcuts: tuple = ()         # shown in the long-press popup
    shape: str = "square"         # square, circle or pill on the home screen


CATALOG = [
    App("phone", "Phone", "phone", "#2f9e5b", True, ("Recent calls", "New contact")),
    App("messages", "Messages", "chat-circle-dots", "#3b76e8", True, ("New message",)),
    App("camera", "Camera", "camera", "#55585f", True, ("Take a selfie", "Record video")),
    App("photos", "Photos", "flower", "#d9633f", False, ("Favourites", "Memories")),
    App("videos", "YouTube", "youtube-logo", "#d8362f", False, ("Search", "Subscriptions")),
    App("settings", "Settings", "gear-six", "#5d6470", True, ("Wi-Fi", "Battery"), "circle"),
    App("store", "Play Store", "google-play-logo", "#1f8a70", True, ("My apps",), "circle"),
    App("chatgpt", "ChatGPT", "open-ai-logo", "#1c1c1f", False, ("New chat",), "pill"),
    App("browser", "Browser", "compass", "#2a7de1", True, ("New tab", "Incognito tab")),
    App("music", "Music", "music-note", "#c2447a", False, ("Shuffle all",)),
    App("calendar", "Calendar", "calendar-dots", "#3f6fd8", False, ("New event",)),
    App("clock", "Clock", "clock", "#2d2f36", True, ("Set alarm", "Start timer")),
    App("maps", "Maps", "map-pin", "#2e9b57", False, ("Home", "Work")),
    App("weather", "Weather", "cloud-sun", "#2f8fc9"),
    App("notes", "Notes", "note", "#c79a1e", False, ("New note",)),
    App("reminders", "Reminders", "list-checks", "#7356d6"),
    App("mail", "Mail", "envelope", "#d2483c", False, ("Compose",)),
    App("files", "Files", "folder", "#3478c6"),
    App("calculator", "Calculator", "calculator", "#44464d"),
    App("wallet", "Wallet", "wallet", "#1e7f63"),
    App("health", "Health", "heart", "#d64565"),
    App("podcasts", "Podcasts", "broadcast", "#8444c4"),
    App("books", "Books", "book-open", "#c46a24"),
    App("games", "Arcade", "game-controller", "#b84a86"),
    App("contacts", "Contacts", "user", "#7a6a58"),
]
APPS = {a.id: a for a in CATALOG}

# id -> (name, columns, rows). One of each fits on the home screen.
WIDGETS = {
    "w:clock": ("Clock", 2, 2),
    "w:weather": ("Weather", 2, 2),
    "w:art": ("Art frame", 2, 2),
    "w:player": ("Music player", 4, 2),
}

# Placeholder content: there is no real audio or weather.
TRACKS = [
    ("THE SMALLEST MAN WHO EVER LIVED", "Taylor Swift", 246),
    ("NIGHT DRIVE", "Demo Artist", 198),
    ("PAPER PLANES AT DAWN", "The Placeholders", 221),
]
TEMPERATURES = ("43°", "31°", "43°")

# (app, title, age, texts) - more than one text makes a stack
NOTIFICATIONS = [
    ("settings", "System", "12m", ["Koko OS 1.1 Software Update Available!", "Security patch installed"]),
    ("messages", "Sam", "27m", ["Are we still on for tonight?", "I booked a table for seven",
                                "Bring the charger", "Dinner is on me", "See you soon"]),
    ("files", "Bluetooth", "1h", ["Successfully received image_current.jpg"]),
    ("mail", "Mail", "1h", ["Your order has shipped"]),
    ("photos", "Memories", "3h", ["Look at this memory from April 2nd"]),
]
INCOMING = ("messages", "Alex", "now", ["Just sent you the photos from Saturday!"])

LAYOUT_VERSION = 3

# Positions are (column, row) on a 4 x 6 grid.
DEFAULT_LAYOUT = {
    "version": LAYOUT_VERSION,
    "dock": ["phone", "messages", "camera", "photos", "videos"],
    "pages": [
        {"w:clock": [0, 0], "w:weather": [2, 0], "w:art": [0, 2], "settings": [2, 2],
         "store": [3, 2], "chatgpt": [2, 3], "w:player": [0, 4]},
        {"browser": [0, 0], "music": [1, 0], "calendar": [2, 0], "clock": [3, 0],
         "maps": [0, 1], "weather": [1, 1], "notes": [2, 1], "mail": [3, 1],
         "f1": [0, 5], "wallet": [2, 5], "health": [3, 5]},
    ],
    "folders": {"f1": {"name": "Utilities", "items": ["files", "calculator", "contacts"]}},
    "shapes": {},
    "uninstalled": [],
}
