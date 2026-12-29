"""Home-screen layout: pages, dock, folders. Pure Python, no UI code."""
import copy
import json
from pathlib import Path

from .apps import APPS, DEFAULT_LAYOUT

COLS, ROWS = 4, 5
PAGE_SIZE = COLS * ROWS
DOCK_SIZE = 4
FOLDER_SIZE = 16


class Layout:
    def __init__(self, data=None):
        self.load(data or DEFAULT_LAYOUT)

    # ---- persistence --------------------------------------------------------
    def load(self, data):
        """Load a saved layout, silently dropping unknown or duplicated ids."""
        data = copy.deepcopy(data)
        seen = set()
        self.deleted = {i for i in data.get("deleted", []) if i in APPS}
        self.folders = {}

        def take(ids, allow_folders=True):
            out = []
            for i in ids:
                if i in seen or i in self.deleted:
                    continue
                if i in APPS:
                    seen.add(i)
                    out.append(i)
                elif allow_folders and i in data.get("folders", {}):
                    seen.add(i)
                    f = data["folders"][i]
                    self.folders[i] = {"name": str(f.get("name", "Folder")),
                                       "items": take(f.get("items", []), False)}
                    out.append(i)
            return out

        dock = take(data.get("dock", []))
        self.dock, spill = dock[:DOCK_SIZE], dock[DOCK_SIZE:]
        self.pages = [take(p) for p in data.get("pages", [])] or [[]]
        self.pages[-1] += spill
        self.normalize()

    def to_dict(self):
        return copy.deepcopy({"dock": self.dock, "pages": self.pages,
                              "folders": self.folders, "deleted": sorted(self.deleted)})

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
    def is_folder(self, item):
        return item in self.folders

    def name(self, item):
        return self.folders[item]["name"] if item in self.folders else APPS[item].name

    def badge(self, item):
        if item in self.folders:
            return sum(APPS[i].badge for i in self.folders[item]["items"])
        return APPS[item].badge

    def on_home(self, app_id):
        lists = [self.dock, *self.pages, *(f["items"] for f in self.folders.values())]
        return any(app_id in l for l in lists)

    def installed(self):
        return sorted((a for a in APPS if a not in self.deleted), key=lambda a: APPS[a].name)

    def locate(self, item):
        """Return (container, index); container is 'dock', a page number or a folder id."""
        if item in self.dock:
            return "dock", self.dock.index(item)
        for p, page in enumerate(self.pages):
            if item in page:
                return p, page.index(item)
        for fid, f in self.folders.items():
            if item in f["items"]:
                return fid, f["items"].index(item)
        return None

    def container(self, key):
        if key == "dock":
            return self.dock
        if isinstance(key, int):
            return self.pages[key]
        return self.folders[key]["items"]

    # ---- editing ------------------------------------------------------------
    def take(self, item):
        """Lift an item out of the layout (no clean-up until normalize())."""
        where = self.locate(item)
        if where:
            self.container(where[0]).remove(item)
        return where

    def put(self, item, key, index):
        target = self.container(key)
        target.insert(max(0, min(index, len(target))), item)

    def can_merge(self, item, target):
        if item == target or item in self.folders:
            return False
        return target not in self.folders or len(self.folders[target]["items"]) < FOLDER_SIZE

    def merge(self, item, target):
        """Drop app `item` onto `target`: join the folder, or create one. Returns folder id."""
        self.take(item)
        if target in self.folders:
            self.folders[target]["items"].append(item)
            return target
        key, index = self.locate(target)
        n = 1
        while f"f{n}" in self.folders:
            n += 1
        fid = f"f{n}"
        self.folders[fid] = {"name": "Folder", "items": [target, item]}
        self.container(key)[index] = fid
        return fid

    def ungroup(self, fid):
        key, index = self.locate(fid)
        self.container(key)[index:index + 1] = self.folders.pop(fid)["items"]
        if key == "dock":                       # whatever doesn't fit goes to page 1
            self.pages[0] += self.dock[DOCK_SIZE:]
            del self.dock[DOCK_SIZE:]
        self.normalize()

    def remove_from_home(self, item):
        self.take(item)
        self.folders.pop(item, None)            # the apps stay in the App Library
        self.normalize()

    def delete_app(self, app_id):
        if APPS[app_id].system:
            return False
        self.take(app_id)
        self.deleted.add(app_id)
        self.normalize()
        return True

    def add_to_home(self, app_id):
        """Put an app in the first page with room. Returns that page number."""
        self.deleted.discard(app_id)
        if not self.on_home(app_id):
            for page in self.pages:
                if len(page) < PAGE_SIZE:
                    page.append(app_id)
                    break
            else:
                self.pages.append([app_id])
        where = self.locate(app_id)[0]
        if where in self.folders:
            where = self.locate(where)[0]
        return where if isinstance(where, int) else 0

    def normalize(self):
        """Dissolve tiny folders, push overflow to the next page, drop empty pages."""
        for fid in list(self.folders):
            items = self.folders[fid]["items"]
            where = self.locate(fid)
            if len(items) <= 1:
                del self.folders[fid]
                if where:
                    self.container(where[0])[where[1]:where[1] + 1] = items
        i = 0
        while i < len(self.pages):
            extra = self.pages[i][PAGE_SIZE:]
            if extra:
                del self.pages[i][PAGE_SIZE:]
                if i + 1 == len(self.pages):
                    self.pages.append([])
                self.pages[i + 1][:0] = extra
            i += 1
        self.pages = [p for p in self.pages if p] or [[]]
