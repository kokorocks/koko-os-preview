"""Turns the controller's state into plain data describing the screen."""
from .apps import APPS, TEMPERATURES, TRACKS, WIDGETS
from .geometry import *                      # noqa: F401,F403


def clamp01(v):
    return max(0.0, min(1.0, v))


class Scene:
    def _tile(self, item, box, **extra):
        kind = self.layout.shape(item)
        folder = item in self.layout.folders
        data = {"key": item, "item": item, "x": box[0], "y": box[1], "w": box[2], "h": box[3],
                "page": 0, "fixed": False, "hidden": False, "kind": kind,
                "name": self.layout.name(item), "dot": self.has_dot(item),
                "mini": tuple(self.layout.folders[item]["items"][:4]) if folder else (),
                "pressed": False, "target": False, "label": self.labels, "instant": False,
                "a": "", "b": "", "c": "", "title": "", "artist": "", "progress": 0.0,
                "playing": False}
        if item == "w:weather":
            data["a"], data["b"], data["c"] = TEMPERATURES
        elif item == "w:player":
            title, artist, length = TRACKS[self.track]
            seconds = int(self.position)
            data.update(title=title, artist=artist, playing=self.playing,
                        a=f"{seconds // 60:02}:{seconds % 60:02}",
                        b=f"{length // 60:02}:{length % 60:02}", progress=seconds / length)
        if kind == "pill":
            data["title"] = self.layout.name(item).upper()
        p = self.press
        if p and p["item"] == item and p["state"] in ("pending", "menu"):
            data["pressed"] = not (item == "w:player")
        data.update(extra)
        return data

    def view(self):
        d, lay, springs = self.drag, self.layout, self.springs
        held = d["item"] if d else None
        target = d["intent"][1] if d and d["intent"][0] == "merge" else None

        # home pages and dock
        icons = []
        for n in range(len(lay.pages)):
            for item, box in self.home_boxes(self.preview_page(n)):
                icons.append(self._tile(item, box, page=n, target=item == target))
        dock = list(lay.dock)
        if d and d["gap"] and d["gap"][0] == "dock" and len(dock) < 5:
            dock.insert(d["gap"][1], held)
        for item, box in self.dock_boxes(dock):
            if item != held:
                kind = "folder" if item in lay.folders else "square"
                icons.append(self._tile(item, box, fixed=True, label=False, kind=kind,
                                        target=item == target))

        # open folder (also drawn while it animates shut)
        folder_icons, panel, title = [], (0, 0, 0, 0), ""
        fid = self.folder or (self.shown_folder if springs["folder"].value > 0.02 and not d else None)
        fp = springs["folder"].value
        if fid in lay.folders:
            items = list(lay.folders[fid]["items"])
            if d and d["gap"] and d["gap"][0] == "fslot":
                items.insert(d["gap"][1], held)
            source = next((b for i, b in self.home_boxes(lay.pages[self.page])
                           + self.dock_boxes(lay.dock) if i == fid), (166, 370, ICON, ICON))
            panel = lerp_box(source, panel_rect(len(items)), fp)
            title = lay.folders[fid]["name"]
            for i, item in enumerate(items):
                if item == held:
                    continue
                small = (source[0] + 9 + (i % 2) * 22, source[1] + 9 + (i // 2 % 2) * 22, 18, 18)
                box = lerp_box(small, folder_box(i, len(items)), fp)
                folder_icons.append(self._tile(item, box, fixed=True, kind="square", label=fp > 0.85,
                                               instant=abs(fp - 1) > 0.02))
        else:
            fp = 0.0

        # drawer
        drawer = []
        dp = springs["drawer"].value
        if dp > 0.001 or self.drawer_open:
            for i, app in enumerate(self.drawer_apps()):
                drawer.append(self._tile(app, drawer_box(i), key="drawer:" + app, kind="square",
                                         label=True, fixed=True))

        # the held (or long-pressed) item, plus the outline of where it will land
        ghost, outline = None, None
        if d:
            (x, y), (w, h) = d["pos"], d["size"]
            row = self._tile(held, (x, y, w, h), fixed=True, hidden=True)
            (folder_icons if self.folder else icons).append(row)
            grow = (0.14 if w <= 72 else 0.04) * springs["lift"].value
            kind = lay.shape(held) if w > 72 or d["source"] == "item" else None
            extra = {} if kind else {"kind": "folder" if held in lay.folders else "square"}
            ghost = self._tile(held, (x - w * grow / 2, y - h * grow / 2, w * (1 + grow), h * (1 + grow)),
                               fixed=True, label=False, pressed=False, **extra)
            spot = d["intent"] if d["intent"][0] == "cell" else d["gap"]
            if spot and spot[0] == "cell" and spot[1] == self.page and d["intent"][0] != "merge":
                outline = home_box(spot[2], lay.span(held), lay.shape(held))
        elif self.menu and self.menu["item"]:
            bx, by, bw, bh = self.menu["box"]
            g = 0.08 * springs["menu"].value
            kind = lay.shape(self.menu["item"]) if bw > 72 else (
                "folder" if self.menu["item"] in lay.folders else "square")
            ghost = self._tile(self.menu["item"], (bx - bw * g / 2, by - bh * g / 2, bw * (1 + g), bh * (1 + g)),
                               fixed=True, label=False, pressed=False, kind=kind)

        # notification shade
        notes = []
        sp = springs["shade"].value
        for i, (note, box) in enumerate(self.note_boxes()):
            app = APPS[note["app"]]
            dx = note["dx"].value
            notes.append({"key": note["key"], "x": box[0] + dx,
                          "y": box[1] - (1 - clamp01(sp)) * (60 + i * 34),
                          "alpha": clamp01(1 - abs(dx) / 340), "title": note["title"],
                          "age": note["age"], "text": note["texts"][0], "count": len(note["texts"]),
                          "item": note["app"], "color": app.color})

        headsup = None
        if self.headsup or (springs["headsup"].value > 0.01 and self.notes):
            note = self.headsup or self.notes[0]
            headsup = {"key": "headsup", "x": 16, "y": 40, "alpha": 1.0, "title": note["title"],
                       "age": note["age"], "text": note["texts"][0], "count": 1,
                       "item": note["app"], "color": APPS[note["app"]].color}

        # recent apps
        cards = []
        op = springs["overview"].value
        if op > 0.001 or self.overview_open:
            current = round(self.ovscroll.value)
            for i, app in enumerate(self.recents):
                box = self.card_box(i)
                alpha = clamp01(op)
                if i == 0:
                    box = lerp_box(self.ov_from, box, clamp01(op))
                    alpha = 1.0 if self.overview_open else clamp01(op)
                p = self.press
                if p and p["state"] == "card-lift" and p["item"] == app or (not p and i == current):
                    box = (box[0], box[1] + self.cardlift.value, box[2], box[3])
                cards.append({"key": app, "x": box[0], "y": box[1], "w": box[2], "h": box[3],
                              "alpha": alpha, "name": APPS[app].name, "item": app,
                              "color": APPS[app].color})

        # the running app: grows from its icon, shrinks back into it
        app = None
        ap = springs["app"].value
        if self.shown_app and (self.launched or ap > 0.02):
            full = tuple(s.value for s in self.appbox)
            box = lerp_box(self.origin, full, ap)
            shrunk = clamp01((W - full[2]) / 120)
            app = {"item": self.shown_app, "name": APPS[self.shown_app].name,
                   "color": APPS[self.shown_app].color, "box": box,
                   "radius": max(lerp(20, 30 * shrunk, clamp01(ap)), 0),
                   "alpha": clamp01(ap * 2.6)}

        top, rows = self.sheet_rows()
        scroll = self.scroll.value
        page_now = max(0.0, min(scroll / W, len(lay.pages) - 1))
        back = self.press if self.press and self.press["state"] == "back" else None
        return {
            "icons": icons, "folder_icons": folder_icons, "drawer_icons": drawer, "notes": notes,
            "cards": cards, "ghost": ghost, "outline": outline, "app": app, "headsup": headsup,
            "scroll": scroll, "page_now": page_now, "page_count": len(lay.pages),
            "shift": -min(max(scroll, 0) * 0.07, 90),
            "panel": panel, "folder_title": title, "folder_p": clamp01(fp),
            "folder_ready": self.folder is not None and not d,
            "drawer_p": clamp01(dp), "drawer_scroll": self.dscroll.value,
            "drawer_focus": self.drawer_focus, "drawer_open": self.drawer_open, "query": self.query,
            "shade_p": clamp01(sp), "overview_p": clamp01(op), "lscroll": self.lscroll.value,
            "toggles": tuple(self.toggles[t] for t in TOGGLES), "brightness": self.brightness,
            "headsup_p": springs["headsup"].value, "dot_count": len(self.notes),
            "menu": self.menu, "menu_p": clamp01(springs["menu"].value), "dialog": self.dialog,
            "sheet_p": clamp01(springs["sheet"].value), "sheet_top": top,
            "sheet_rows": tuple((WIDGETS[w][0], f"{WIDGETS[w][1]} x {WIDGETS[w][2]}") for w, _ in rows),
            "dragging": bool(d), "can_uninstall": bool(d) and self.can_uninstall(held), "zone": d["intent"][1] if d and d["intent"][0] == "zone" else "",
            "toast": self.toast, "toast_p": clamp01(springs["toast"].value),
            "back_p": clamp01(springs["back"].value), "back_y": back["y"] if back else 400,
            "back_right": bool(back and back["x"] > W / 2),
            "wallpaper": self.wallpaper,
        }
