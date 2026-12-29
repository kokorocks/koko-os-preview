"""Input handling: turns pointer events into launcher state.

No Slint imports here, so every gesture can be tested without a window.
`down / move / up / tick` drive it, and scene.py describes what to draw.
"""
import math

from .apps import APPS, INCOMING, NOTIFICATIONS, TRACKS, WIDGETS
from .geometry import *                      # noqa: F401,F403  (layout constants)
from .model import COLS, DOCK_SIZE, FOLDER_SIZE, ROWS, Layout
from .motion import Spring
from .scene import Scene

LONG_PRESS = 0.32          # seconds
SLOP = 8                   # movement that turns a press into a gesture
REORDER_DWELL = 0.16       # hover this long before icons move aside
EDGE_DWELL = 0.45
LEAVE_DWELL = 0.18
MERGE_RADIUS = 30
HOLD_STILL = 0.14          # pause during a swipe-up to open recent apps


class Controller(Scene):
    def __init__(self, layout: Layout, save=lambda: None):
        self.layout = layout
        self.save = save
        self.page = 0
        self.press = self.drag = self.menu = self.dialog = None
        self.folder = self.shown_folder = None
        self.drawer_open = self.shade_open = self.overview_open = self.sheet_open = False
        self.drawer_focus = 0              # bumped to move the keyboard to the search box
        self.query = ""
        self.launched = self.shown_app = None
        self.origin = (166, 370, ICON, ICON)
        self.recents, self.ov_from = [], FULL
        self.toggles = {"wifi": True, "bluetooth": True, "torch": False, "dnd": False}
        self.brightness = 1.0
        self.labels, self.wallpaper = True, 0
        self.playing, self.track, self.position = True, 0, 150.0
        self.toast, self.toast_until = "", 0.0
        self.now = 0.0
        self.last_tick = self.started = None
        self.note_ids = 0
        self.notes = [self._note(n) for n in NOTIFICATIONS]
        self.headsup, self.headsup_until, self.incoming_sent = None, 0.0, False

        self.scroll = Spring(0, 420, 0.95, 0.05)
        self.springs = {n: Spring() for n in
                        ("drawer", "shade", "overview", "app", "folder", "menu", "sheet",
                         "headsup", "lift", "toast", "back")}
        self.springs["folder"] = Spring(0, 620, 0.85)
        self.springs["app"] = Spring(0, 460, 0.95)
        self.dscroll = Spring(0, 260, 1.0, 0.05)      # drawer scroll
        self.lscroll = Spring(0, 260, 1.0, 0.05)      # notification list scroll
        self.ovscroll = Spring(0, 420, 0.9)           # recents carousel (in cards)
        self.cardlift = Spring(0, 500, 0.9, 0.05)
        self.appbox = [Spring(v, 460, 0.9, 0.05) for v in FULL]

    def _note(self, n):
        app, title, age, texts = n
        self.note_ids += 1
        return {"key": f"n{self.note_ids}", "app": app, "title": title, "age": age,
                "texts": list(texts), "dx": Spring(0, 380, 0.9, 0.05), "leave_at": None}

    # ---- small helpers ------------------------------------------------------
    def can_uninstall(self, item):
        """System apps, widgets and folders can only be removed from the home screen."""
        return item in APPS and not APPS[item].system

    def has_dot(self, item):
        apps = self.layout.folders[item]["items"] if item in self.layout.folders else [item]
        return any(n["app"] in apps for n in self.notes)

    def home_boxes(self, page):
        lay = self.layout
        return [(i, home_box(c, lay.span(i), lay.shape(i))) for i, c in page.items()]

    def dock_boxes(self, items):
        return [(item, dock_box(i, len(items))) for i, item in enumerate(items)]

    def drawer_apps(self):
        q = self.query.strip().lower()
        return [a for a in self.layout.installed() if q in APPS[a].name.lower()]

    def drawer_limit(self):
        rows = math.ceil(len(self.drawer_apps()) / COLS)
        return max(0, rows * DRAWER_ROW + 40 - (H - DRAWER_TOP))

    def note_boxes(self):
        return [(n, (NOTE_X, NOTE_TOP + i * NOTE_STEP - self.lscroll.value, NOTE_W, NOTE_H))
                for i, n in enumerate(self.notes)]

    def list_limit(self):
        return max(0, len(self.notes) * NOTE_STEP - (NOTE_BOTTOM - NOTE_TOP))

    def card_box(self, i):
        return W / 2 - CARD_W / 2 - (i - self.ovscroll.value) * CARD_STEP, CARD_Y, CARD_W, CARD_H

    def sheet_rows(self):
        missing = [w for w in WIDGETS if self.layout.locate(w) is None]
        top = H - 96 - max(1, len(missing)) * 64
        return top, [(w, (20, top + 64 + i * 64, 350, 54)) for i, w in enumerate(missing)]

    def can_go_back(self):
        return bool(self.launched or self.drawer_open or self.shade_open or self.overview_open
                    or self.folder or self.sheet_open)

    # ---- hit testing --------------------------------------------------------
    def hit(self, x, y):
        """(kind, item, box) for whatever is under the pointer."""
        nothing = ("empty", None, None)
        if self.headsup and inside(x, y, (12, 40, 366, NOTE_H)):
            return "headsup", self.headsup, None
        if y >= NAV_TOP:
            return nothing
        if self.sheet_open:
            top, rows = self.sheet_rows()
            for item, box in rows:
                if inside(x, y, box):
                    return "widget-row", item, box
            return ("outside" if y < top else "empty"), None, None
        if self.shade_open:
            for i, name in enumerate(TOGGLES):
                if inside(x, y, toggle_box(i)):
                    return "toggle", name, toggle_box(i)
            if inside(x, y, BRIGHTNESS):
                return "brightness", None, BRIGHTNESS
            if self.notes and inside(x, y, CLEAR_NOTES):
                return "clear-notes", None, CLEAR_NOTES
            if NOTE_TOP <= y <= NOTE_BOTTOM:
                for note, box in self.note_boxes():
                    if inside(x, y, box):
                        return "note", note, box
            return nothing
        if self.overview_open:
            if self.recents and inside(x, y, CLEAR_RECENTS):
                return "clear-recents", None, None
            for i, app in enumerate(self.recents):
                if inside(x, y, self.card_box(i)):
                    return "card", app, self.card_box(i)
            return nothing
        if self.launched:
            return "app", None, None
        if self.drawer_open:
            if y >= DRAWER_TOP:
                for i, app in enumerate(self.drawer_apps()):
                    bx, by, w, h = drawer_box(i)
                    box = bx, by + DRAWER_TOP - self.dscroll.value, w, h
                    if over_item(x, y, box):
                        return "drawer-item", app, box
            return nothing
        if self.folder:
            items = self.layout.folders[self.folder]["items"]
            for i, item in enumerate(items):
                box = folder_box(i, len(items))
                if over_item(x, y, box):
                    return "folder-item", item, box
            return ("panel" if inside(x, y, panel_rect(len(items))) else "outside"), None, None
        for item, box in self.home_boxes(self.layout.pages[self.page]) + self.dock_boxes(self.layout.dock):
            if over_item(x, y, box):
                return "item", item, box
        if inside(x, y, SEARCH_PILL):
            return "search", None, SEARCH_PILL
        return nothing

    # ---- pointer events -----------------------------------------------------
    def down(self, x, y, now):
        self.now = now
        kind, item, box = self.hit(x, y)
        zone = ""
        if y >= NAV_TOP:
            zone = "nav"
        elif (x <= EDGE_BACK or x >= W - EDGE_BACK) and self.can_go_back():
            zone = "edge"
        elif y <= STATUS_H + 8:
            zone = "top"
        self.press = {"x": x, "y": y, "t": now, "kind": kind, "item": item, "box": box, "zone": zone,
                      "state": "pending", "samples": [(now, x, y)], "still_since": now,
                      "start": {"drawer": self.springs["drawer"].value, "scroll": self.scroll.value,
                                "dscroll": self.dscroll.value, "lscroll": self.lscroll.value,
                                "ov": self.ovscroll.value}}
        # grabbing something that is still coasting stops it
        for s in (self.dscroll, self.lscroll):
            s.set(s.value)
        if kind == "brightness":
            self.press["state"] = "slider"
            self._set_brightness(x)

    def move(self, x, y, now):
        p = self.press
        if not p:
            return
        self.now = now
        last = p["samples"][-1]
        if math.hypot(x - last[1], y - last[2]) > 3:
            p["still_since"] = now
            p["hold"] = False
        p["samples"] = [s for s in p["samples"] if now - s[0] < 0.09] + [(now, x, y)]
        dx, dy = x - p["x"], y - p["y"]
        if p["state"] in ("pending", "menu") and math.hypot(dx, dy) > SLOP:
            p["state"] = self._classify(p, dx, dy, x, y, now)
        state = p["state"]
        if state == "drag":
            p["moved"] = True
            self._drag_to(x, y, now)
        elif state == "pages":
            limit = (len(self.layout.pages) - 1) * W
            value = p["start"]["scroll"] - dx
            if value < 0:
                value /= 3
            elif value > limit:
                value = limit + (value - limit) / 3
            self.scroll.set(value)
        elif state == "drawer":
            base = p["start"]["drawer"]
            self.springs["drawer"].set(max(0.0, min(1.0, base - dy / 420)))
        elif state == "shade-open":
            self.springs["shade"].set(max(0.0, min(1.0, dy / 320)))
        elif state == "shade-close":
            self.springs["shade"].set(max(0.0, min(1.0, 1 + dy / 420)))
        elif state == "drawer-scroll":
            self._rubber(self.dscroll, p["start"]["dscroll"] - dy, self.drawer_limit())
        elif state == "list":
            self._rubber(self.lscroll, p["start"]["lscroll"] - dy, self.list_limit())
        elif state == "note-swipe":
            p["item"]["dx"].set(dx)
        elif state == "cards":
            value = p["start"]["ov"] + dx / CARD_STEP
            top = max(0, len(self.recents) - 1)
            if value < 0:
                value /= 3
            elif value > top:
                value = top + (value - top) / 3
            self.ovscroll.set(value)
        elif state == "card-lift":
            self.cardlift.set(min(0.0, dy))
        elif state == "app":
            self._drag_app(dx, dy)
        elif state == "back":
            inward = dx if p["x"] < W / 2 else -dx
            self.springs["back"].set(max(0.0, min(1.0, inward / 60)))
        elif state == "slider":
            self._set_brightness(x)
        elif state == "scrub":
            self._scrub(x - p["box"][0], p["box"])

    @staticmethod
    def _rubber(spring, value, limit):
        if value < 0:
            value /= 3
        elif value > limit:
            value = limit + (value - limit) / 3
        spring.set(value)

    def _classify(self, p, dx, dy, x, y, now):
        """The press has moved: decide which gesture it is."""
        kind, vertical = p["kind"], abs(dy) > abs(dx)
        if p["state"] == "menu":
            if kind in ("item", "drawer-item", "folder-item"):
                self._start_drag(x, y, now)
                return "drag"
            return "menu"
        if p["zone"] == "nav":
            if vertical and dy < 0:
                if self.launched:
                    return "app"
                return "shade-close" if self.shade_open else "home-swipe"
            return "quick" if self.launched and not vertical else "ignore"
        if p["zone"] == "edge" and not vertical and (dx > 0) == (p["x"] < W / 2):
            return "back"
        if kind == "headsup":
            return "headsup"
        if self.sheet_open:
            return "sheet-close" if vertical and dy > 0 else "ignore"
        if self.shade_open:
            if kind == "note" and not vertical:
                return "note-swipe"
            if not vertical:
                return "ignore"
            scrollable = self.list_limit() > 0 and NOTE_TOP <= p["y"] <= NOTE_BOTTOM
            if scrollable and not (dy < 0 and self.lscroll.value >= self.list_limit() - 1):
                return "list"
            return "shade-close" if dy < 0 else "ignore"
        if p["zone"] == "top" and vertical and dy > 0:
            return "shade-open"
        if self.overview_open:
            if not vertical:
                return "cards"
            return "card-lift" if dy < 0 and kind == "card" else "ignore"
        if self.launched:
            return "ignore"
        if self.drawer_open:
            if not vertical:
                return "ignore"
            return "drawer" if dy > 0 and self.dscroll.value <= 1 else "drawer-scroll"
        if self.folder:
            return "folder-close" if vertical and kind in ("outside", "panel") else "ignore"
        if kind == "item" and p["item"] == "w:player" and not vertical:
            lx, ly = p["x"] - p["box"][0], p["y"] - p["box"][1]
            if ly < p["box"][3] - PLAYER_BAR:
                return "track"
            if WAVE_LEFT - 12 <= lx <= p["box"][2] - WAVE_RIGHT + 12:
                return "scrub"
        if not vertical:
            return "pages"
        return "shade-open" if dy > 0 else "drawer"

    def _velocity(self, now):
        s = [q for q in self.press_samples if now - q[0] < 0.1]
        if len(s) < 2:
            return 0.0, 0.0
        dt = max(s[-1][0] - s[0][0], 1 / 120)
        return (s[-1][1] - s[0][1]) / dt, (s[-1][2] - s[0][2]) / dt

    def up(self, x, y, now):
        p, self.press = self.press, None
        if not p:
            return
        self.now = now
        self.press_samples = p["samples"]
        vx, vy = self._velocity(now)
        dx, dy, state = x - p["x"], y - p["y"], p["state"]
        springs = self.springs
        springs["back"].target = 0

        if state == "pending":
            self._tap(p, now)
        elif state == "drag":
            if not p.get("moved"):
                self.press = p
                self.cancel()
            else:
                self.press = p
                self._drag_to(x, y, now)
                self.press = None
                self._drop()
        elif state == "pages":
            here = self.scroll.value - vx * 0.18
            base = round(p["start"]["scroll"] / W)
            target = max(base - 1, min(base + 1, round(here / W)))
            self.page = max(0, min(target, len(self.layout.pages) - 1))
            self.scroll.velocity = -vx
        elif state == "drawer":
            value = springs["drawer"].value
            opening = p["start"]["drawer"] < 0.5
            keep = (value > 0.22 or vy < -450) and vy < 450 if opening else value > 0.78 and vy < 450
            self.open_drawer() if keep else self.close_drawer()
        elif state == "shade-open":
            self.shade_open = (springs["shade"].value > 0.3 or vy > 450) and vy > -450
            if self.shade_open:
                self._opened_shade()
        elif state == "shade-close":
            self.shade_open = not (springs["shade"].value < 0.75 or vy < -450)
        elif state == "drawer-scroll":
            self._fling(self.dscroll, vy, self.drawer_limit())
        elif state == "list":
            self._fling(self.lscroll, vy, self.list_limit())
        elif state == "note-swipe":
            note = p["item"]
            if abs(dx) > 120 or (abs(vx) > 600 and abs(dx) > 30):
                self.dismiss(note, 1 if dx > 0 else -1)
            else:
                note["dx"].target = 0
        elif state == "cards":
            target = round(self.ovscroll.value + vx * 0.14 / CARD_STEP)
            self.ovscroll.target = max(0, min(target, len(self.recents) - 1))
            self.ovscroll.velocity = vx / CARD_STEP
        elif state == "card-lift":
            if (dy < -150 or vy < -600) and p["item"] in self.recents:
                self.recents.remove(p["item"])
                self.cardlift.set(0)
                self.ovscroll.target = max(0, min(self.ovscroll.target, len(self.recents) - 1))
            else:
                self.cardlift.target = 0
        elif state == "app":
            if p.get("hold"):
                self.open_overview()
            elif dy < -110 or vy < -550:
                self.close_app()
            else:
                for spring, full in zip(self.appbox, FULL):
                    spring.target = full
        elif state == "home-swipe":
            if p.get("hold") or (dy < -220 and abs(vy) < 500):
                self.open_overview()
            elif dy < -20:
                self.go_home()
        elif state == "quick":
            self._quick_switch(dx, vx)
        elif state == "back":
            if (dx if p["x"] < W / 2 else -dx) > 45:
                self.back()
        elif state == "folder-close":
            if abs(dy) > 50:
                self.close_folder()
        elif state == "sheet-close":
            if dy > 60:
                self.sheet_open = False
        elif state == "headsup":
            if dy < -15 or abs(dx) > 80:
                self.headsup = None
        elif state == "track":
            if abs(dx) > 40:
                self.next_track(1 if dx < 0 else -1)

    def cancel(self):
        if self.drag:
            self.layout.load(self.drag["snapshot"])
            self.drag = None
            self.page = min(self.page, len(self.layout.pages) - 1)
        self.press = None
        self.springs["back"].target = 0
        for spring, full in zip(self.appbox, FULL):
            spring.target = full

    def secondary(self, x, y, now):
        """Right click = long press, handy with a mouse."""
        self.down(x, y, now)
        self._long_press(self.press)
        self.press = None

    @staticmethod
    def _fling(spring, velocity, limit):
        spring.target = max(0.0, min(limit, spring.value - velocity * 0.22))
        spring.velocity = -velocity

    # ---- time ---------------------------------------------------------------
    def tick(self, now):
        dt = 0.0 if self.last_tick is None else max(0.0, min(now - self.last_tick, 0.05))
        self.now = self.last_tick = now
        if self.started is None:
            self.started = now
        if self.playing:
            self.position = (self.position + dt) % TRACKS[self.track][2]
        if self.toast and now >= self.toast_until:
            self.toast = ""
        if not self.incoming_sent and now - self.started > 12 and not (self.press or self.drag):
            self.incoming_sent = True
            self.notify(INCOMING)
        if self.headsup and now >= self.headsup_until and not (self.press and self.press["kind"] == "headsup"):
            self.headsup = None

        p = self.press
        if p:
            if p["state"] == "pending" and now - p["t"] >= LONG_PRESS:
                self._long_press(p)
            elif p["state"] in ("app", "home-swipe") and now - p["still_since"] >= HOLD_STILL:
                if p["y"] - p["samples"][-1][2] > 70:
                    p["hold"] = True
            elif p["state"] == "drag":
                self._dwell(now)
        self._step(dt, now)

    def _step(self, dt, now):
        state = self.press["state"] if self.press else ""
        if state != "pages":
            self.scroll.target = self.page * W
            self.scroll.step(dt)
        wanted = {"drawer": self.drawer_open, "shade": self.shade_open, "overview": self.overview_open,
                  "app": self.launched is not None, "folder": self.folder is not None,
                  "menu": self.menu is not None, "sheet": self.sheet_open,
                  "headsup": self.headsup is not None, "lift": self.drag is not None,
                  "toast": bool(self.toast), "back": state == "back"}
        driven = {"drawer": state == "drawer", "shade": state.startswith("shade"), "back": state == "back"}
        for name, spring in self.springs.items():
            if not driven.get(name):
                spring.target = 1.0 if wanted[name] else 0.0
                spring.step(dt)
        for spring in (self.dscroll, self.lscroll, self.ovscroll, self.cardlift, *self.appbox):
            spring.step(dt)
        for note in list(self.notes):
            if note["leave_at"] is not None and now >= note["leave_at"]:
                note["dx"].target = note["dir"] * 460
            if state != "note-swipe" or self.press["item"] is not note:
                note["dx"].step(dt)
            if note["leave_at"] is not None and abs(note["dx"].value) > 370:
                self.notes.remove(note)
                self.lscroll.target = min(self.lscroll.target, self.list_limit())
        if self.folder:
            self.shown_folder = self.folder
        if self.launched:
            self.shown_app = self.launched

    def _long_press(self, p):
        kind = p["kind"]
        if kind in ("item", "drawer-item", "folder-item"):
            self._open_menu(p)
            p["state"] = "menu"
        elif kind == "empty" and not self.can_go_back() and p["zone"] == "":
            self._home_menu(p["x"], p["y"])
            p["state"] = "ignore"

    # ---- dragging -----------------------------------------------------------
    def _start_drag(self, x, y, now):
        p = self.press
        item, kind = p["item"], p["kind"]
        snapshot = self.layout.to_dict()
        where = self.layout.locate(item)
        gap = None
        if kind == "item" and where == "dock":
            gap = ("dock", self.layout.dock.index(item))
        elif kind == "item" and isinstance(where, int):
            gap = ("cell", where, self.layout.pages[where][item])
        elif kind == "folder-item":
            gap = ("fslot", self.layout.folders[self.folder]["items"].index(item))
        self.layout.take(item)
        bx, by, bw, bh = p["box"]
        ox, oy = p["x"] - bx, p["y"] - by
        if kind == "drawer-item":
            self.close_drawer()
        self.drag = {"item": item, "snapshot": snapshot, "offset": (ox, oy), "size": (bw, bh),
                     "gap": gap, "intent": ("stay",), "since": now, "pos": (x - ox, y - oy),
                     "source": kind}
        self.menu = None
        p["state"] = "drag"
        self._drag_to(x, y, now)

    def _drag_to(self, x, y, now):
        d = self.drag
        d["pos"] = (x - d["offset"][0], y - d["offset"][1])
        intent = self._intent(x, y)
        if intent != d["intent"]:
            d["intent"], d["since"] = intent, now
        self._dwell(now)

    def preview_page(self, n):
        """Page n as it is drawn mid-drag: others already moved out of the way."""
        page = self.layout.pages[n]
        d = self.drag
        if d and d["gap"] and d["gap"][0] == "cell" and d["gap"][1] == n:
            moved = self.layout.arrange(page, d["item"], d["gap"][2])
            if moved:
                return {i: c for i, c in moved.items() if i != d["item"]}
        return page

    def _intent(self, x, y):
        """What dropping (or resting) here would do."""
        d, lay = self.drag, self.layout
        item = d["item"]
        cx = d["pos"][0] + d["size"][0] / 2
        cy = d["pos"][1] + d["size"][1] / 2

        def near(box):
            bx, by = centre(box)
            return math.hypot(cx - bx, cy - by) <= MERGE_RADIUS

        if self.folder:
            count = len(lay.folders[self.folder]["items"]) + 1
            px, py, pw, ph = panel_rect(count)
            if not inside(x, y, (px, py, pw, ph)):
                return ("leave",)
            col = int((x - px - (pw - COLS * FCELL_W) / 2) // FCELL_W)
            row = int((y - py - 12) // FCELL_H)
            index = max(0, row) * COLS + max(0, min(col, COLS - 1))
            return ("fslot", min(index, count - 1))
        if y < ZONE_BOTTOM:
            return ("zone", "uninstall" if x >= W / 2 and self.can_uninstall(item) else "remove")
        if y >= DOCK_TOP:
            if item in WIDGETS:
                return ("stay",)
            shown = list(lay.dock)
            if d["gap"] and d["gap"][0] == "dock":
                shown.insert(d["gap"][1], item)
            for other, box in self.dock_boxes(shown):
                if other != item and near(box) and lay.can_merge(item, other):
                    return ("merge", other)
            if len(lay.dock) >= DOCK_SIZE:
                return ("stay",)
            n = len(lay.dock) + 1
            return ("dock", max(0, min(int((x - (W - n * DOCK_SLOT) / 2) // DOCK_SLOT), n - 1)))
        if x < 20:
            return ("edge", -1)
        if x > W - 20:
            return ("edge", 1)
        for other, box in self.home_boxes(self.preview_page(self.page)):
            if near(box) and lay.can_merge(item, other):
                return ("merge", other)
        w, h = lay.span(item)
        cell = lay.clamp(item, (round((cx - GRID_X) / CELL_W - w / 2),
                                round((cy - GRID_Y) / CELL_H - h / 2)))
        if lay.arrange(lay.pages[self.page], item, cell) is None:
            return ("stay",)
        return ("cell", self.page, cell)

    def _dwell(self, now):
        d = self.drag
        kind, waited = d["intent"][0], now - d["since"]
        if kind in ("cell", "dock", "fslot") and waited >= REORDER_DWELL:
            d["gap"] = d["intent"]
        elif kind == "edge" and waited >= EDGE_DWELL:
            self._flip(d["intent"][1])
            d["since"] = now
        elif kind == "leave" and waited >= LEAVE_DWELL:
            self.folder = None               # keep dragging over the home screen
            d["gap"] = None
            d["intent"], d["since"] = ("stay",), now

    def _flip(self, step):
        target = self.page + step
        if target < 0:
            return
        if target >= len(self.layout.pages):
            if not self.layout.pages[-1]:
                return                       # only ever one spare blank page
            self.layout.pages.append({})
        self.page = target

    def _drop(self):
        d, lay = self.drag, self.layout
        item, intent = d["item"], d["intent"]
        self.drag = None
        if intent[0] == "zone":
            lay.load(d["snapshot"])          # put it back, then ask / apply
            if intent[1] == "remove":
                if d["source"] != "drawer-item":
                    self.remove(item)
            else:
                self.confirm_uninstall(item)
            self._settle()
            return
        if intent[0] == "merge":
            self._finish(lay.merge(item, intent[1]))
            return
        spot = intent if intent[0] in ("cell", "dock", "fslot") else d["gap"]
        if self.folder:
            index = spot[1] if spot and spot[0] == "fslot" else FOLDER_SIZE
            lay.folders[self.folder]["items"].insert(index, item)
        elif spot and spot[0] == "dock" and len(lay.dock) < DOCK_SIZE and item not in WIDGETS:
            lay.dock.insert(spot[1], item)
        else:
            placed = None
            if spot and spot[0] == "cell" and spot[1] == self.page:
                placed = lay.arrange(lay.pages[self.page], item, spot[2])
            if placed is None:
                free = lay.nearest_free(lay.pages[self.page], item, (0, 0))
                placed = dict(lay.pages[self.page], **{item: free}) if free else None
            if placed is None:               # nowhere to go: undo the whole drag
                lay.load(d["snapshot"])
                self.show_toast("No room there")
            else:
                lay.pages[self.page] = placed
        self._finish(item)

    def _finish(self, item):
        self.layout.tidy()
        where = self.layout.locate(item)
        if where in self.layout.folders and where != self.folder:
            where = self.layout.locate(where)
        if isinstance(where, int):
            self.page = where
        self._settle()
        self.save()

    def _settle(self):
        self.page = max(0, min(self.page, len(self.layout.pages) - 1))
        if self.folder not in self.layout.folders:
            self.folder = None

    # ---- taps ---------------------------------------------------------------
    def _tap(self, p, now):
        kind, item = p["kind"], p["item"]
        if kind in ("item", "drawer-item", "folder-item"):
            if item == "w:player":
                self._tap_player(p["x"] - p["box"][0], p["y"] - p["box"][1], p["box"])
            elif item in WIDGETS:
                pass
            elif item in self.layout.folders:
                self.folder = item
            else:
                self.launch(item, p["box"])
        elif kind == "outside":
            self.close_folder()
            self.sheet_open = False
        elif kind == "search":
            self.open_drawer(focus=True)
        elif kind == "toggle":
            self.toggles[item] = not self.toggles[item]
        elif kind == "note":
            self._tap_note(item, p["box"])
        elif kind == "clear-notes":
            self.clear_notes(now)
        elif kind == "card":
            self.launch(item, p["box"])
        elif kind == "clear-recents":
            self.recents.clear()
            self.overview_open = False
        elif kind == "empty" and self.overview_open:
            self.overview_open = False
        elif kind == "widget-row":
            self.page = self.layout.add_to_home(item)
            self.sheet_open = False
            self.save()
        elif kind == "headsup":
            note, self.headsup = item, None
            self.notes = [n for n in self.notes if n is not note]
            self.launch(note["app"], (12, 40, 366, NOTE_H))

    def _tap_player(self, x, y, box):
        w, h = box[2], box[3]
        if y < h - PLAYER_BAR:
            return
        if x <= PLAYER_BAR:
            self.playing = not self.playing
        elif WAVE_LEFT <= x <= w - WAVE_RIGHT:
            self._scrub(x, box)

    def _scrub(self, x, box):
        share = (x - WAVE_LEFT) / (box[2] - WAVE_LEFT - WAVE_RIGHT)
        self.position = max(0.0, min(1.0, share)) * (TRACKS[self.track][2] - 1)

    def next_track(self, step):
        self.track = (self.track + step) % len(TRACKS)
        self.position = 0.0

    def _set_brightness(self, x):
        self.brightness = max(0.15, min(1.0, (x - BRIGHTNESS[0]) / BRIGHTNESS[2]))

    # ---- notifications ------------------------------------------------------
    def notify(self, spec):
        note = self._note(spec)
        self.notes.insert(0, note)
        if not (self.toggles["dnd"] or self.shade_open):
            self.headsup, self.headsup_until = note, self.now + 4.5

    def dismiss(self, note, direction=1, delay=0.0):
        note["leave_at"], note["dir"] = self.now + delay, direction

    def clear_notes(self, now):
        self.now = now
        for i, note in enumerate(self.notes):
            self.dismiss(note, 1, i * 0.045)

    def _tap_note(self, note, box):
        index = self.notes.index(note)
        if len(note["texts"]) > 1:           # expand the stack
            singles = [self._note((note["app"], note["title"], note["age"], [t])) for t in note["texts"]]
            self.notes[index:index + 1] = singles
            return
        self.notes.remove(note)
        self.shade_open = False
        self.launch(note["app"], box)

    def _opened_shade(self):
        self.menu = self.headsup = None
        self.lscroll.set(0)

    # ---- menus and dialogs --------------------------------------------------
    def _popup(self, entries, box, item=None):
        bx, by, bw, bh = box
        h = len(entries) * 46 + 12
        x = max(12, min(bx + bw / 2 - 116, W - 244))
        y = by - h - 12 if by - h - 12 > 40 else min(by + bh + 14, H - h - 12)
        self.menu = {"item": item, "box": box, "x": x, "y": y, "entries": entries}

    def _open_menu(self, p):
        item, kind, lay = p["item"], p["kind"], self.layout
        if item in WIDGETS:
            entries = [("Remove", "remove", True)]
        elif item in lay.folders:
            entries = [("Rename", "rename", False), ("Ungroup", "ungroup", False), ("Remove", "remove", True)]
        else:
            app = APPS[item]
            entries = [(a, "shortcut", False) for a in app.shortcuts]
            if kind == "drawer-item":
                entries.append(("Add to Home", "add", False))
            else:
                if isinstance(lay.locate(item), int):
                    entries.append(("Change shape", "shape", False))
                entries.append(("Remove", "remove", False))
            entries.append(("App info", "info", False))
            if not app.system:
                entries.append(("Uninstall", "uninstall", True))
        self._popup(entries, p["box"], item)

    def _home_menu(self, x, y):
        labels = "Hide app names" if self.labels else "Show app names"
        self._popup([("Wallpaper", "wallpaper", False), ("Widgets", "widgets", False),
                     (labels, "labels", False), ("Reset home screen", "reset", True)], (x - 1, y - 1, 2, 2))

    def menu_select(self, index):
        menu, self.menu = self.menu, None
        if not menu or not 0 <= index < len(menu["entries"]):
            return
        label, action, _ = menu["entries"][index]
        item = menu["item"]
        if action == "shortcut":
            self.launch(item, menu["box"])
            self.show_toast(label)
        elif action == "info":
            kind = "System app" if APPS[item].system else "Installed app"
            self.show_toast(f"{APPS[item].name}: {kind}")
        elif action == "remove":
            self.remove(item)
        elif action == "uninstall":
            self.confirm_uninstall(item)
        elif action == "add":
            self.page = self.layout.add_to_home(item)
            self.close_drawer()
            self.save()
        elif action == "shape":
            self._change_shape(item)
        elif action == "rename":
            self.folder = item
        elif action == "ungroup":
            self._ungroup(item)
        elif action == "wallpaper":
            self.wallpaper = (self.wallpaper + 1) % 3
        elif action == "widgets":
            self.sheet_open = True
        elif action == "labels":
            self.labels = not self.labels
        elif action == "reset":
            self.dialog = {"title": "Reset home screen?", "message": "Your pages and folders will be lost.",
                           "buttons": [("Cancel", lambda: None, False), ("Reset", self.reset, True)]}

    def _change_shape(self, item):
        lay = self.layout
        order = ("square", "circle", "pill")
        before = lay.to_dict()
        lay.shapes[item] = order[(order.index(lay.shape(item)) + 1) % 3]
        n = lay.locate(item)
        if lay.shape(item) == "pill":
            moved = lay.arrange(lay.pages[n], item, lay.pages[n][item])
            if moved is None:
                lay.load(before)
                self.show_toast("Not enough room for a wider icon")
                return
            lay.pages[n] = moved
        self.save()

    def _ungroup(self, fid):
        lay = self.layout
        where = lay.locate(fid)
        apps = lay.folders[fid]["items"][:]
        spot = lay.pages[where].get(fid, (0, 0)) if isinstance(where, int) else (0, 0)
        lay.take(fid)
        del lay.folders[fid]
        page = where if isinstance(where, int) else 0
        for app in apps:
            free = lay.nearest_free(lay.pages[page], app, spot)
            if free:
                lay.pages[page][app] = free
            else:
                lay.add_to_home(app)
        self.folder = None
        self.save()

    def remove(self, item):
        self.layout.remove(item)
        self._settle()
        self.save()

    def confirm_uninstall(self, item):
        if item not in APPS:
            self.show_toast("Only apps can be uninstalled")
        elif APPS[item].system:
            self.show_toast(f"{APPS[item].name} is part of the system")
        else:
            self.dialog = {"title": f"Uninstall {APPS[item].name}?", "message": "Its data will be deleted.",
                           "buttons": [("Cancel", lambda: None, False),
                                       ("Uninstall", lambda: self._uninstall(item), True)]}

    def _uninstall(self, item):
        self.layout.uninstall(item)
        self.recents = [a for a in self.recents if a != item]
        self.notes = [n for n in self.notes if n["app"] != item]
        self._settle()
        self.save()

    def dialog_select(self, index):
        dialog, self.dialog = self.dialog, None
        if dialog and 0 <= index < len(dialog["buttons"]):
            dialog["buttons"][index][1]()

    def reset(self):
        self.layout.load(Layout().to_dict())
        self.page, self.folder, self.labels = 0, None, True
        self.save()

    # ---- screens ------------------------------------------------------------
    def open_drawer(self, focus=False):
        if not self.drawer_open:
            self.dscroll.set(0)
        self.drawer_open = True
        if focus:
            self.drawer_focus += 1

    def close_drawer(self):
        self.drawer_open, self.query = False, ""

    def search(self, text):
        self.query = text
        self.dscroll.set(0)

    def submit_search(self):
        found = self.drawer_apps()
        if self.query and found:
            self.launch(found[0])

    def icon_rect(self, app):
        """Where an app's icon is right now, so it can zoom back into it."""
        for item, box in self.home_boxes(self.layout.pages[self.page]) + self.dock_boxes(self.layout.dock):
            if item == app or (item in self.layout.folders and app in self.layout.folders[item]["items"]):
                return box
        return W / 2 - 20, H / 2 + 40, 40, 40

    def launch(self, app, box=None):
        self.origin = box or self.icon_rect(app)
        self.launched = self.shown_app = app
        self.recents = [app] + [a for a in self.recents if a != app][:7]
        self.notes = [n for n in self.notes if n["app"] != app]
        for spring, full in zip(self.appbox, FULL):
            spring.set(full)
        self.springs["app"].set(0)
        self.springs["app"].target = 1
        self.shade_open = self.overview_open = self.sheet_open = False
        self.menu = self.headsup = None
        self.close_drawer()

    def close_app(self):
        if self.launched:
            self.origin = self.icon_rect(self.launched)
            self.launched = None

    def _drag_app(self, dx, dy):
        scale = 1 - max(0.0, min(-dy / 620, 0.62))
        w, h = W * scale, H * scale
        bottom = H + min(0.0, dy) * 0.5
        for spring, value in zip(self.appbox, (W / 2 - w / 2 + dx * 0.6, bottom - h, w, h)):
            spring.set(value)

    def open_overview(self):
        if self.launched:
            self.ov_from = tuple(s.value for s in self.appbox)
            self.launched = None
            self.springs["app"].set(0)
            self.springs["overview"].set(0.01)
        else:
            self.ov_from = FULL
        self.ovscroll.set(0)
        self.cardlift.set(0)
        self.overview_open = True
        self.folder, self.menu = None, None
        self.close_drawer()

    def _quick_switch(self, dx, vx):
        """Swipe sideways on the bottom strip to hop between recent apps."""
        if self.launched not in self.recents or not (abs(dx) > 70 or abs(vx) > 500):
            return
        i = self.recents.index(self.launched) + (1 if dx > 0 else -1)
        if 0 <= i < len(self.recents):
            self.launched = self.shown_app = self.recents[i]
            self.appbox[0].set(-W if dx > 0 else W)
            self.appbox[0].target = 0

    def back(self):
        self.menu = None
        if self.dialog:
            self.dialog = None
        elif self.sheet_open:
            self.sheet_open = False
        elif self.shade_open:
            self.shade_open = False
        elif self.overview_open:
            self.overview_open = False
        elif self.launched:
            self.close_app()
        elif self.drawer_open:
            self.close_drawer()
        elif self.folder:
            self.close_folder()
        else:
            self.page = 0

    def go_home(self):
        self.close_app()
        self.close_drawer()
        self.close_folder()
        self.shade_open = self.overview_open = self.sheet_open = False
        self.menu = self.dialog = None
        self.page = 0

    def step_page(self, step):
        if not (self.can_go_back() or self.press or self.menu):
            self.page = max(0, min(self.page + step, len(self.layout.pages) - 1))

    def wheel(self, dx, dy):
        if self.press:
            return
        if self.drawer_open:
            self.dscroll.target = max(0, min(self.drawer_limit(), self.dscroll.target - dy * 1.4))
        elif self.shade_open:
            self.lscroll.target = max(0, min(self.list_limit(), self.lscroll.target - dy * 1.4))
        elif self.overview_open:
            step = 1 if (dy or dx) > 0 else -1
            self.ovscroll.target = max(0, min(len(self.recents) - 1, round(self.ovscroll.target) + step))
        elif abs(dx) > 0 or abs(dy) > 0:
            if not self.scroll.moving:
                self.step_page(-1 if (dx or dy) > 0 else 1)

    def close_folder(self):
        self.folder = None

    def rename(self, text):
        if self.folder:
            self.layout.folders[self.folder]["name"] = text.strip()[:24] or "Folder"
            self.save()

    def show_toast(self, text, seconds=2.0):
        self.toast, self.toast_until = text, self.now + seconds
