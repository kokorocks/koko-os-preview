"""Gesture state machine and screen geometry.

The UI forwards raw pointer events here with a timestamp. `view()` returns plain
data describing what should be on screen. Nothing in this file imports Slint, so
every interaction can be unit-tested without a window.
"""
import math

from .apps import APPS
from .model import COLS, DOCK_SIZE, FOLDER_SIZE, PAGE_SIZE, ROWS, Layout

WIDTH, HEIGHT = 390, 800
ICON = 62
GRID_X, GRID_Y, CELL_W, CELL_H = 15, 100, 90, 108
DOCK_TOP, DOCK_ICON_Y, DOCK_SLOT = 690, 701, 86
ZONE_BOTTOM = 94                      # drag here (top of screen) to remove/delete
PANEL_X, PANEL_W, FCELL_W, FCELL_H = 25, 340, 82, 100
LIB_Y, LIB_CELL_H = 120, 96
PILL = (145, 650, 100, 28)

LONG_PRESS = 0.45                     # seconds
EDIT_LIFT = 0.15
REORDER_DWELL = 0.28                  # pointer must rest before icons move aside
MERGE_DWELL = 0.12
EDGE_DWELL = 0.55
LEAVE_DWELL = 0.30
SLOP = 8                              # movement that turns a press into a drag
MERGE_RADIUS = 24
EDGE = 20


def grid_pos(i):
    return GRID_X + (i % COLS) * CELL_W + (CELL_W - ICON) / 2, GRID_Y + (i // COLS) * CELL_H + 6


def dock_pos(i, n):
    left = (WIDTH - n * DOCK_SLOT) / 2
    return left + i * DOCK_SLOT + (DOCK_SLOT - ICON) / 2, DOCK_ICON_Y


def panel_rect(count):
    rows = max(1, math.ceil(count / COLS))
    h = rows * FCELL_H + 24
    return PANEL_X, max(190, (HEIGHT - h) / 2), PANEL_W, h


def folder_pos(i, count):
    px, py, pw, _ = panel_rect(count)
    left = px + (pw - COLS * FCELL_W) / 2
    return left + (i % COLS) * FCELL_W + (FCELL_W - ICON) / 2, py + 18 + (i // COLS) * FCELL_H


def lib_pos(i):
    return grid_pos(i)[0], LIB_Y + (i // COLS) * LIB_CELL_H


def inside(x, y, rect):
    rx, ry, rw, rh = rect
    return rx <= x <= rx + rw and ry <= y <= ry + rh


def over_icon(x, y, pos):
    return pos[0] - 8 <= x <= pos[0] + ICON + 8 and pos[1] - 6 <= y <= pos[1] + ICON + 22


class Controller:
    def __init__(self, layout: Layout, save=lambda: None):
        self.layout = layout
        self.save = save
        self.page = 0
        self.edit = False
        self.folder = None            # id of the open folder
        self.renaming = False
        self.menu = None              # {item, x, y, entries:[(label, action, danger)]}
        self.dialog = None            # {title, message, buttons:[(label, callback, danger)]}
        self.launched = None          # app id of the running "app"
        self.launch_origin = (WIDTH / 2, HEIGHT / 2)
        self.search_open = False
        self.query = ""
        self.toast = ""
        self.toast_until = 0
        self.read_badges = set()
        self.wallpaper = 0
        self.press = None
        self.drag = None
        self.swipe_dx = 0

    # ---- small helpers ------------------------------------------------------
    @property
    def library_page(self):
        return len(self.layout.pages)

    @property
    def on_library(self):
        return self.page >= self.library_page

    def badge(self, item):
        if item in self.layout.folders:
            return sum(self.badge(i) for i in self.layout.folders[item]["items"])
        return 0 if item in self.read_badges else APPS[item].badge

    def _page_preview(self):
        """Pages as currently displayed: the drag gap is None and overflow cascades."""
        pages = [list(p) for p in self.layout.pages]
        gap = self.drag and self.drag["gap"]
        if gap and isinstance(gap[0], int) and gap[0] < len(pages):
            pages[gap[0]].insert(gap[1], None)
        i = 0
        while i < len(pages):
            extra = pages[i][PAGE_SIZE:]
            if extra:
                del pages[i][PAGE_SIZE:]
                if i + 1 == len(pages):
                    pages.append([])
                pages[i + 1][:0] = extra
            i += 1
        return pages

    def _with_gap(self, key):
        items = list(self.layout.container(key))
        gap = self.drag and self.drag["gap"]
        if gap and gap[0] == key:
            items.insert(gap[1], None)
        return items

    # ---- hit testing --------------------------------------------------------
    def hit(self, x, y):
        """Return (kind, item, icon_position)."""
        if self.folder:
            items = self.layout.folders[self.folder]["items"]
            for i, item in enumerate(items):
                pos = folder_pos(i, len(items))
                if self.edit and abs(x - pos[0]) <= 13 and abs(y - pos[1]) <= 13:
                    return "remove", item, pos
                if over_icon(x, y, pos):
                    return "item", item, pos
            rect = panel_rect(len(items))
            return ("panel" if inside(x, y, rect) else "outside"), None, None
        if self.on_library:
            for i, item in enumerate(self.layout.installed()):
                pos = lib_pos(i)
                if not self.layout.on_home(item) and abs(x - pos[0] - ICON) <= 14 and abs(y - pos[1]) <= 14:
                    return "add", item, pos
                if over_icon(x, y, pos):
                    return "library", item, pos
            return "empty", None, None
        cells = [(item, grid_pos(i)) for i, item in enumerate(self.layout.pages[self.page])]
        cells += [(item, dock_pos(i, len(self.layout.dock))) for i, item in enumerate(self.layout.dock)]
        for item, pos in cells:
            if self.edit and abs(x - pos[0]) <= 13 and abs(y - pos[1]) <= 13:
                return "remove", item, pos
            if over_icon(x, y, pos):
                return "item", item, pos
        if not self.edit and inside(x, y, PILL):
            return "pill", None, None
        return "empty", None, None

    # ---- pointer events -----------------------------------------------------
    def down(self, x, y, now):
        kind, item, pos = self.hit(x, y)
        self.press = {"x": x, "y": y, "t": now, "kind": kind, "item": item, "pos": pos,
                      "state": "pending", "last": (x, now)}
        self.renaming = False

    def move(self, x, y, now):
        p = self.press
        if not p:
            return
        dx, dy = x - p["x"], y - p["y"]
        if p["state"] in ("pending", "menu") and math.hypot(dx, dy) > SLOP:
            movable = p["kind"] == "item" or (p["kind"] == "remove" and self.edit)
            if p["state"] == "menu" and not movable:
                return                                    # keep the menu open
            if movable and (self.edit or p["state"] == "menu"):
                self._start_drag(x, y, now)
            elif self.folder:
                p["state"] = "ignore"
            elif abs(dx) > abs(dy):
                p["state"] = "swipe"
            elif dy > 0 and not self.on_library and not self.edit:
                p["state"] = "pull"
            else:
                p["state"] = "ignore"
        if p["state"] == "swipe":
            limit = self.library_page
            if (self.page == 0 and dx > 0) or (self.page == limit and dx < 0):
                dx /= 3                                   # rubber band
            self.swipe_dx = dx
            p["speed"] = (x - p["last"][0]) / max(now - p["last"][1], 1e-3)
            p["last"] = (x, now)
        elif p["state"] == "drag":
            p["moved"] = p.get("moved") or math.hypot(dx, dy) > SLOP
            self._drag_to(x, y, now)

    def up(self, x, y, now):
        p, self.press = self.press, None
        if not p:
            return
        state = p["state"]
        if state == "pending":
            self._tap(p)
        elif state == "drag" and not (p.get("moved") or math.hypot(x - p["x"], y - p["y"]) > SLOP):
            self.press = p                                # lifted but never moved
            self.cancel()
            if p["item"] in self.layout.folders:
                self.folder = p["item"]
        elif state == "drag":
            self.press = p
            self._drag_to(x, y, now)
            self.press = None
            self._drop()
        elif state == "swipe":
            dx = x - p["x"]
            flick = abs(p.get("speed", 0)) > 500 and abs(dx) > 25
            if dx < -90 or (flick and dx < 0):
                self.page = min(self.page + 1, self.library_page)
            elif dx > 90 or (flick and dx > 0):
                self.page = max(self.page - 1, 0)
            self.swipe_dx = 0
        elif state == "pull" and y - p["y"] > 70:
            self.open_search()

    def cancel(self):
        if self.drag:
            self.layout.load(self.drag["snapshot"])
            self.drag = None
            self.page = min(self.page, self.library_page)
        self.press, self.swipe_dx = None, 0

    def tick(self, now):
        if self.toast and now >= self.toast_until:
            self.toast = ""
        p = self.press
        if not p:
            return
        held = now - p["t"]
        if p["state"] == "pending":
            if self.edit and p["kind"] == "item" and held >= EDIT_LIFT and not self.on_library:
                self._start_drag(p["x"], p["y"], now)
            elif held >= LONG_PRESS:
                if p["kind"] in ("item", "library"):
                    self._open_menu(p)
                    p["state"] = "menu"
                elif p["kind"] == "empty" and not self.on_library:
                    self.edit = True
                    p["state"] = "ignore"
        elif p["state"] == "drag":
            self._dwell(now)

    # ---- dragging -----------------------------------------------------------
    def _start_drag(self, x, y, now):
        p = self.press
        item = p["item"]
        snapshot = self.layout.to_dict()
        where = self.layout.take(item)
        ox, oy = p["x"] - p["pos"][0], p["y"] - p["pos"][1]
        self.drag = {"item": item, "snapshot": snapshot, "offset": (ox, oy), "gap": where,
                     "intent": ("stay",), "since": now, "armed": False, "pos": (x - ox, y - oy)}
        self.menu = None
        self.edit = True
        p["state"] = "drag"
        self._drag_to(x, y, now)

    def _drag_to(self, x, y, now):
        d = self.drag
        ox, oy = d["offset"]
        d["pos"] = (x - ox, y - oy)
        intent = self._intent(x, y)
        if intent != d["intent"]:
            d["intent"], d["since"], d["armed"] = intent, now, False
        self._dwell(now)

    def _intent(self, x, y):
        """What would happen if the pointer rested here."""
        d = self.drag
        item = d["item"]
        if self.folder:
            count = len(self.layout.folders[self.folder]["items"]) + 1
            if not inside(x, y, panel_rect(count)):
                return ("leave",)
            px, py, pw, _ = panel_rect(count)
            col = int((x - px - (pw - COLS * FCELL_W) / 2) // FCELL_W)
            row = int((y - py - 12) // FCELL_H)
            index = max(0, row) * COLS + max(0, min(col, COLS - 1))
            return ("slot", self.folder, min(index, count - 1))
        if y < ZONE_BOTTOM:
            return ("zone", "remove" if x < WIDTH / 2 else "delete")
        if y >= DOCK_TOP:
            shown = self._with_gap("dock")
            for i, other in enumerate(shown):
                if other and self._near(x, y, dock_pos(i, len(shown))) and self.layout.can_merge(item, other):
                    return ("merge", other)
            if len(self.layout.dock) >= DOCK_SIZE:
                return ("stay",)
            n = len(self.layout.dock) + 1
            left = (WIDTH - n * DOCK_SLOT) / 2
            return ("slot", "dock", max(0, min(int((x - left) // DOCK_SLOT), n - 1)))
        if x < EDGE:
            return ("edge", -1)
        if x > WIDTH - EDGE:
            return ("edge", 1)
        col = max(0, min(int((x - GRID_X) // CELL_W), COLS - 1))
        row = max(0, min(int((y - GRID_Y) // CELL_H), ROWS - 1))
        cell = row * COLS + col
        shown = self._page_preview()[self.page]
        other = shown[cell] if cell < len(shown) else None
        if other:
            if self._near(x, y, grid_pos(cell)) and self.layout.can_merge(item, other):
                return ("merge", other)
        elif cell < len(shown):
            return ("stay",)                     # already hovering the gap
        return ("slot", self.page, min(cell, len(self.layout.pages[self.page])))

    @staticmethod
    def _near(x, y, pos):
        return math.hypot(x - pos[0] - ICON / 2, y - pos[1] - ICON / 2) <= MERGE_RADIUS

    def _dwell(self, now):
        d = self.drag
        kind, waited = d["intent"][0], now - d["since"]
        if kind == "slot" and waited >= REORDER_DWELL:
            d["gap"] = d["intent"][1:]
        elif kind == "merge" and waited >= MERGE_DWELL:
            d["armed"] = True
        elif kind == "edge" and waited >= EDGE_DWELL:
            self._flip(d["intent"][1])
            d["since"] = now
        elif kind == "leave" and waited >= LEAVE_DWELL:
            self.folder = None                   # carry on dragging on the home screen
            d["gap"] = None
            d["intent"], d["since"] = ("stay",), now

    def _flip(self, step):
        target = self.page + step
        if target < 0:
            return
        if target >= self.library_page:
            if not self.layout.pages[-1]:
                return                           # only ever one spare blank page
            self.layout.pages.append([])
        self.page = target

    def _drop(self):
        d = self.drag
        item, intent, gap = d["item"], d["intent"], d["gap"]
        layout = self.layout
        if intent[0] == "zone":
            self._drop_on_zone(item, intent[1])
            return
        if intent[0] == "merge":
            fid = layout.merge(item, intent[1])
            self.drag = None
            self._finish(fid)
            return
        if intent[0] == "slot":
            gap = intent[1:]
        if self.folder:
            gap = gap or (self.folder, FOLDER_SIZE)
        elif gap is None or (gap[0] != "dock" and gap[0] != self.page):
            gap = (self.page, len(layout.pages[self.page]))
        layout.put(item, *gap)
        self.drag = None
        self._finish(item)

    def _drop_on_zone(self, item, zone):
        snapshot = self.drag["snapshot"]
        self.layout.load(snapshot)               # put it back, then ask / apply
        self.drag = None
        if zone == "remove":
            self.remove_from_home(item)
        else:
            self.confirm_delete(item)
        self.page = min(self.page, self.library_page - 1)

    def _finish(self, item):
        """Tidy up after an edit and keep `item` on screen."""
        self.layout.normalize()
        where = self.layout.locate(item)
        if where:
            key = where[0]
            if key in self.layout.folders and key != self.folder:
                key = self.layout.locate(key)[0]
            if isinstance(key, int):
                self.page = key
        self.page = min(self.page, self.library_page - 1)
        if self.folder not in self.layout.folders:
            self.folder = None
        self.save()

    # ---- taps, menus, dialogs ----------------------------------------------
    def _tap(self, p):
        kind, item = p["kind"], p["item"]
        if kind == "remove":
            self.ask_remove(item)
        elif kind == "add":
            self.add_to_home(item)
        elif kind in ("item", "library"):
            if item in self.layout.folders:
                self.folder = item
            elif not self.edit:
                self.launch(item, p["pos"])
        elif kind == "outside":
            self.close_folder()
        elif kind == "pill":
            self.open_search()
        elif kind == "empty" and self.edit:
            self.done()

    def _open_menu(self, p):
        item, (ix, iy) = p["item"], p["pos"]
        entries = []
        if item in self.layout.folders:
            entries = [("Rename", "rename", False), ("Edit Home Screen", "edit", False),
                       ("Ungroup Folder", "ungroup", False), ("Remove Folder", "remove", True)]
        else:
            app = APPS[item]
            entries = [(a, "quick:" + a, False) for a in app.actions]
            if p["kind"] == "library":
                if not self.layout.on_home(item):
                    entries.append(("Add to Home Screen", "add", False))
            else:
                entries += [("Edit Home Screen", "edit", False),
                            ("Remove from Home Screen", "remove", False)]
            if not app.system:
                entries.append(("Delete App", "delete", True))
        if not entries:
            return
        h = len(entries) * 44
        x = max(12, min(ix - 20, WIDTH - 252))
        y = iy + ICON + 34 if iy + ICON + 34 + h < HEIGHT - 20 else iy - h - 16
        self.menu = {"item": item, "x": x, "y": y, "pos": (ix, iy), "entries": entries}

    def menu_select(self, index):
        menu, self.menu = self.menu, None
        if not menu or not 0 <= index < len(menu["entries"]):
            return
        label, action, _ = menu["entries"][index]
        item = menu["item"]
        if action.startswith("quick:"):
            self.launch(item, menu["pos"])
            self.show_toast(label)
        elif action == "edit":
            self.edit = True
        elif action == "rename":
            self.folder, self.renaming = item, True
        elif action == "ungroup":
            self.layout.ungroup(item)
            self.folder = None
            self._finish(item)
        elif action == "remove":
            self.remove_from_home(item)
        elif action == "add":
            self.add_to_home(item)
        elif action == "delete":
            self.confirm_delete(item)

    def ask_remove(self, item):
        name = self.layout.name(item)
        if item in self.layout.folders:
            buttons = [("Ungroup Apps", lambda: self._ungroup(item), False),
                       ("Remove Folder", lambda: self.remove_from_home(item), True)]
        else:
            buttons = []
            if not APPS[item].system:
                buttons.append(("Delete App", lambda: self._delete(item), True))
            buttons.append(("Remove from Home Screen", lambda: self.remove_from_home(item), False))
        self.dialog = {"title": f"Remove “{name}”?", "message": "Removed apps stay in the App Library.",
                       "buttons": buttons + [("Cancel", lambda: None, False)]}

    def confirm_delete(self, item):
        if item in self.layout.folders:
            self.ask_remove(item)
        elif APPS[item].system:
            self.show_toast(f"{APPS[item].name} is a system app and can't be deleted")
        else:
            self.dialog = {"title": f"Delete “{APPS[item].name}”?",
                           "message": "This also deletes its data.",
                           "buttons": [("Delete", lambda: self._delete(item), True),
                                       ("Cancel", lambda: None, False)]}

    def dialog_select(self, index):
        dialog, self.dialog = self.dialog, None
        if dialog and 0 <= index < len(dialog["buttons"]):
            dialog["buttons"][index][1]()

    def _ungroup(self, fid):
        self.layout.ungroup(fid)
        self.folder = None
        self._finish(fid)

    def _delete(self, item):
        self.layout.delete_app(item)
        self._after_removal()

    def remove_from_home(self, item):
        self.layout.remove_from_home(item)
        self._after_removal()

    def _after_removal(self):
        if self.folder not in self.layout.folders:
            self.folder = None
        if not self.on_library or self.page > self.library_page:
            self.page = min(self.page, self.library_page - 1)
        self.save()

    def add_to_home(self, item):
        page = self.layout.add_to_home(item)
        self.page = page
        self.save()
        self.show_toast(f"{APPS[item].name} added to Home Screen")

    # ---- other screens ------------------------------------------------------
    def launch(self, item, pos=None):
        self.launched = item
        self.launch_origin = pos or (WIDTH / 2 - ICON / 2, HEIGHT / 2)
        self.read_badges.add(item)
        self.search_open = False

    def go_home(self):
        if self.launched:
            self.launched = None
        elif self.search_open:
            self.search_open = False
        elif self.folder:
            self.close_folder()
        elif self.edit:
            self.done()
        else:
            self.page = 0
        self.menu = self.dialog = None

    def done(self):
        self.edit = False
        self.save()

    def close_folder(self):
        self.folder, self.renaming = None, False

    def start_rename(self):
        if self.folder:
            self.renaming = True

    def rename(self, text, finished=False):
        if self.folder:
            self.layout.folders[self.folder]["name"] = text.strip()[:24] or "Folder"
            self.save()
        if finished:
            self.renaming = False

    def open_search(self):
        self.search_open, self.query = True, ""

    def search_results(self):
        q = self.query.strip().lower()
        return [a for a in self.layout.installed() if q in APPS[a].name.lower()][:8]

    def reset(self):
        self.layout.load(Layout().to_dict())
        self.read_badges.clear()
        self.page, self.folder, self.edit = 0, None, False
        self.save()

    def next_wallpaper(self):
        self.wallpaper = (self.wallpaper + 1) % 4

    def show_toast(self, text, seconds=2.0):
        import time
        self.toast, self.toast_until = text, time.monotonic() + seconds

    # ---- what to draw -------------------------------------------------------
    def _icon(self, item, pos, page=0, fixed=False, hidden=False, **extra):
        is_folder = item in self.layout.folders
        data = {"key": item, "item": item, "x": pos[0], "y": pos[1], "page": page, "fixed": fixed,
                "hidden": hidden, "folder": is_folder, "name": self.layout.name(item),
                "badge": self.badge(item),
                "mini": tuple(self.layout.folders[item]["items"][:9]) if is_folder else (),
                "removable": self.edit, "addable": False, "target": False}
        data.update(extra)
        return data

    def view(self):
        d = self.drag
        held = d["item"] if d else None
        target = d["intent"][1] if d and d["armed"] else None
        dock_drop = 160 if self.on_library else 0
        icons, folder_icons = [], []

        pages = self._page_preview()
        for p, items in enumerate(pages):
            for i, item in enumerate(items):
                if item:
                    icons.append(self._icon(item, grid_pos(i), p, target=item == target))
        dock = self._with_gap("dock")
        for i, item in enumerate(dock):
            if item:
                x, y = dock_pos(i, len(dock))
                icons.append(self._icon(item, (x, y + dock_drop), fixed=True, target=item == target))
        for i, item in enumerate(self.layout.installed()):
            icons.append(self._icon(item, lib_pos(i), len(pages), key="lib:" + item, removable=False,
                                    addable=not self.layout.on_home(item)))

        if self.folder:
            items = self._with_gap(self.folder)
            for i, item in enumerate(items):
                if item:
                    folder_icons.append(self._icon(item, folder_pos(i, len(items)), fixed=True))
        if d:
            # The held icon stays in its list (hidden) so it glides home from the finger.
            row = self._icon(held, d["pos"], fixed=True, hidden=True)
            (folder_icons if self.folder else icons).append(row)

        ghost = None
        if d:
            ghost = self._icon(held, d["pos"], fixed=True, removable=False)
        elif self.menu:
            ghost = self._icon(self.menu["item"], self.menu["pos"], fixed=True, removable=False)

        panel = (0, 0, 0, 0)
        if self.folder:
            panel = panel_rect(len(self._with_gap(self.folder)))

        swiping = bool(self.press and self.press["state"] == "swipe")
        scroll = self.page * WIDTH - (self.swipe_dx if swiping else 0)
        progress = max(0.0, min(1.0, scroll / WIDTH - (self.library_page - 1)))
        return {
            "icons": icons, "folder_icons": folder_icons, "ghost": ghost, "lifted": bool(d),
            "scroll": scroll, "swiping": swiping, "page": self.page, "page_count": len(pages),
            "library_progress": progress, "edit": self.edit,
            "zone": d["intent"][1] if d and d["intent"][0] == "zone" else "",
            "dragging": bool(d), "folder": self.folder, "panel": panel,
            "folder_name": self.layout.folders[self.folder]["name"] if self.folder else "",
            "renaming": self.renaming, "menu": self.menu, "dialog": self.dialog,
            "launched": self.launched, "launch_origin": self.launch_origin,
            "search_open": self.search_open,
            "results": self.search_results() if self.search_open else [],
            "toast": self.toast, "wallpaper": self.wallpaper,
        }
