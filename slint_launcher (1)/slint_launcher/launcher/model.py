"""Home screen layout, Android style: items stay in the grid cell you drop them in.

Pure Python. A page is a dict {item: (column, row)}; the dock is a list.
"""
import copy
import json
from pathlib import Path

from .apps import APPS, DEFAULT_LAYOUT, LAYOUT_VERSION, WIDGETS

COLS, ROWS = 4, 6
DOCK_SIZE = 5
FOLDER_SIZE = 16


class Layout:
    def __init__(self, data=None):
        self.load(data or DEFAULT_LAYOUT)

    # ---- persistence --------------------------------------------------------
    def load(self, data):
        """Load a layout, dropping anything unknown, duplicated or overlapping."""
        if data.get("version") != LAYOUT_VERSION:
            data = DEFAULT_LAYOUT
        data = copy.deepcopy(data)
        self.uninstalled = {i for i in data.get("uninstalled", []) if i in APPS}
        self.shapes = {i: s for i, s in data.get("shapes", {}).items() if i in APPS}
        seen = set(self.uninstalled)
        self.folders = {}

        def valid(item):
            if item in seen:
                return False
            if item in APPS or item in WIDGETS:
                seen.add(item)
                return True
            folder = data.get("folders", {}).get(item)
            if not folder:
                return False
            seen.add(item)
            apps = []
            for app in folder.get("items", []):
                if app in APPS and app not in seen:
                    seen.add(app)
                    apps.append(app)
            self.folders[item] = {"name": str(folder.get("name", "Folder")), "items": apps}
            return True

        self.dock = [i for i in data.get("dock", []) if i not in WIDGETS and valid(i)][:DOCK_SIZE]
        self.pages = []
        for saved in data.get("pages", []):
            page = {}
            self.pages.append(page)
            for item, (col, row) in saved.items():
                if valid(item):
                    spot = (col, row) if self.free(page, item, (col, row)) else self.nearest_free(page, item, (col, row))
                    if spot:
                        page[item] = tuple(spot)
        self.pages = self.pages or [{}]
        self.tidy()

    def to_dict(self):
        return copy.deepcopy({
            "version": LAYOUT_VERSION, "dock": self.dock,
            "pages": [{i: list(c) for i, c in p.items()} for p in self.pages],
            "folders": self.folders, "shapes": self.shapes,
            "uninstalled": sorted(self.uninstalled)})

    def save(self, path: Path):
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2))
        tmp.replace(path)

    @classmethod
    def from_file(cls, path: Path):
        try:
            return cls(json.loads(path.read_text()))
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return cls()

    # ---- queries ------------------------------------------------------------
    def name(self, item):
        if item in WIDGETS:
            return WIDGETS[item][0]
        return self.folders[item]["name"] if item in self.folders else APPS[item].name

    def shape(self, item):
        """square, circle, pill, folder, clock, weather, art or player."""
        if item in WIDGETS:
            return item[2:]
        if item in self.folders:
            return "folder"
        return self.shapes.get(item, APPS[item].shape)

    def span(self, item):
        if item in WIDGETS:
            return WIDGETS[item][1:]
        return (2, 1) if item in APPS and self.shape(item) == "pill" else (1, 1)

    def cells(self, item, spot):
        w, h = self.span(item)
        return {(spot[0] + x, spot[1] + y) for x in range(w) for y in range(h)}

    def clamp(self, item, spot):
        w, h = self.span(item)
        return max(0, min(spot[0], COLS - w)), max(0, min(spot[1], ROWS - h))

    def free(self, page, item, spot):
        if self.clamp(item, spot) != tuple(spot):
            return False
        used = set()
        for other, at in page.items():
            if other != item:
                used |= self.cells(other, at)
        return not self.cells(item, spot) & used

    def nearest_free(self, page, item, want):
        spots = [(c, r) for r in range(ROWS) for c in range(COLS) if self.free(page, item, (c, r))]
        if not spots:
            return None
        return min(spots, key=lambda s: ((s[0] - want[0]) ** 2 + (s[1] - want[1]) ** 2, s[1], s[0]))

    def arrange(self, page, item, spot):
        """The page with `item` at `spot`, pushing others out of the way. None if impossible."""
        spot = self.clamp(item, spot)
        taken = self.cells(item, spot)
        result = {item: spot}
        displaced = []
        for other, at in page.items():
            if other == item:
                continue
            if self.cells(other, at) & taken:
                displaced.append(other)
            else:
                result[other] = at
        # big things first, they are hardest to place
        for other in sorted(displaced, key=lambda o: -len(self.cells(o, page[o]))):
            new = self.nearest_free(result, other, page[other])
            if new is None:
                return None
            result[other] = new
        return result

    def locate(self, item):
        """'dock', a page number, a folder id, or None."""
        if item in self.dock:
            return "dock"
        for n, page in enumerate(self.pages):
            if item in page:
                return n
        for fid, folder in self.folders.items():
            if item in folder["items"]:
                return fid
        return None

    def installed(self):
        return sorted((a for a in APPS if a not in self.uninstalled), key=lambda a: APPS[a].name.lower())

    # ---- editing ------------------------------------------------------------
    def take(self, item):
        where = self.locate(item)
        if where == "dock":
            self.dock.remove(item)
        elif isinstance(where, int):
            del self.pages[where][item]
        elif where:
            self.folders[where]["items"].remove(item)
        return where

    def can_merge(self, item, target):
        if item == target or item not in APPS or target in WIDGETS:
            return False
        if target in self.folders:
            return len(self.folders[target]["items"]) < FOLDER_SIZE
        return self.shape(target) != "pill"

    def merge(self, item, target):
        """Drop app `item` on `target`: join the folder or create one. Returns folder id."""
        self.take(item)
        if target in self.folders:
            self.folders[target]["items"].append(item)
            return target
        n = 1
        while f"f{n}" in self.folders:
            n += 1
        fid = f"f{n}"
        where = self.locate(target)
        self.folders[fid] = {"name": "Folder", "items": [target, item]}
        if where == "dock":
            self.dock[self.dock.index(target)] = fid
        else:
            self.pages[where][fid] = self.pages[where].pop(target)
        return fid

    def add_to_home(self, item):
        """Put an app or widget in the first free spot. Returns the page number."""
        self.uninstalled.discard(item)
        where = self.locate(item)
        if where is not None:
            if where in self.folders:
                where = self.locate(where)
            return where if isinstance(where, int) else 0
        for n, page in enumerate(self.pages):
            spot = self.nearest_free(page, item, (0, 0))
            if spot:
                page[item] = spot
                return n
        self.pages.append({item: (0, 0)})
        return len(self.pages) - 1

    def remove(self, item):
        """Take off the home screen (the app stays in the drawer)."""
        self.take(item)
        self.folders.pop(item, None)
        self.tidy()

    def uninstall(self, app):
        if APPS[app].system:
            return False
        self.take(app)
        self.uninstalled.add(app)
        self.tidy()
        return True

    def tidy(self):
        """Dissolve folders with fewer than two apps and drop empty pages."""
        for fid in list(self.folders):
            items = self.folders[fid]["items"]
            if len(items) > 1:
                continue
            where = self.locate(fid)
            del self.folders[fid]
            if where == "dock":
                i = self.dock.index(fid)
                self.dock[i:i + 1] = items
            elif isinstance(where, int):
                spot = self.pages[where].pop(fid)
                if items:
                    self.pages[where][items[0]] = spot
        self.pages = [p for p in self.pages if p] or [{}]
