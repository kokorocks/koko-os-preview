"""Connects the Controller to the Slint window."""
import datetime
import time
from pathlib import Path

import slint

from .apps import APPS
from .controller import Controller
from .model import Layout

UI = Path(__file__).resolve().parent.parent / "ui" / "main.slint"


class App:
    def __init__(self, save_path: Path):
        self.ns = slint.load_file(str(UI))
        self.window = self.ns.Launcher()
        self.images = {i: slint.Image.load_from_svg_data(a.svg().encode()) for i, a in APPS.items()}
        self.blank = slint.Image()
        layout = Layout.from_file(save_path)
        self.controller = Controller(layout, save=lambda: layout.save(save_path))
        self.models = {"icons": ([], [], slint.ListModel([])), "folder_icons": ([], [], slint.ListModel([]))}
        self.cache = {}
        self._connect()
        self.refresh()
        self.timer = slint.Timer()
        self.timer.start(slint.TimerMode.Repeated, datetime.timedelta(milliseconds=30), self._tick)

    def run(self):
        self.window.run()

    # ---- events ---------------------------------------------------------------
    def _connect(self):
        w, c = self.window, self.controller

        def on(fn):
            def handler(*args):
                fn(*args)
                self.refresh()
            return handler

        w.pointer_down = on(lambda x, y: c.down(x, y, time.monotonic()))
        w.pointer_move = on(lambda x, y: c.move(x, y, time.monotonic()))
        w.pointer_up = on(lambda x, y: c.up(x, y, time.monotonic()))
        w.pointer_cancel = on(c.cancel)
        w.wheel = on(self._wheel)
        w.done = on(c.done)
        w.reset = on(c.reset)
        w.next_wallpaper = on(c.next_wallpaper)
        w.menu_selected = on(c.menu_select)
        w.menu_dismissed = on(lambda: setattr(c, "menu", None))
        w.dialog_selected = on(c.dialog_select)
        w.title_clicked = on(c.start_rename)
        w.rename = on(c.rename)
        w.search_edited = on(lambda text: setattr(c, "query", text))
        w.search_picked = on(self._pick)
        w.search_closed = on(lambda: setattr(c, "search_open", False))
        w.go_home = on(c.go_home)
        self.last_wheel = 0

    def _wheel(self, delta):
        c, now = self.controller, time.monotonic()
        if delta and not (c.folder or c.press or c.menu or c.launched or c.search_open) and now - self.last_wheel > 0.3:
            self.last_wheel = now
            c.page = max(0, min(c.page + (-1 if delta > 0 else 1), c.library_page))

    def _pick(self, index):
        results = self.controller.search_results()
        if 0 <= index < len(results):
            self.controller.launch(results[index])

    def _tick(self):
        self.controller.tick(time.monotonic())
        self.refresh()

    # ---- drawing --------------------------------------------------------------
    def _struct(self, d):
        item = d["item"]
        return self.ns.IconData(
            x=d["x"], y=d["y"], page=d["page"], fixed=d["fixed"], hidden=d["hidden"],
            folder=d["folder"], name=d["name"],
            image=self.blank if d["folder"] else self.images[item],
            mini=slint.ListModel([self.images[i] for i in d["mini"]]),
            badge=d["badge"], removable=d["removable"], addable=d["addable"], target=d["target"],
            phase=float(sum(map(ord, d["key"])) * 47 % 360),
        )

    def _sync(self, prop, rows):
        """Update rows in place (keyed by id) so Slint keeps elements and animates them."""
        keys, data, model = self.models[prop]
        wanted = {r["key"]: r for r in rows}
        for i in reversed(range(len(keys))):
            if keys[i] not in wanted:
                del keys[i], data[i], model[i]
        for i, key in enumerate(keys):
            if data[i] != wanted[key]:
                data[i] = wanted[key]
                model.set_row_data(i, self._struct(wanted[key]))
        for key, row in wanted.items():
            if key not in keys:
                keys.append(key)
                data.append(row)
                model.append(self._struct(row))

    def _set(self, name, value, build=lambda v: v):
        if name not in self.cache or self.cache[name] != value:
            self.cache[name] = value
            setattr(self.window, name, build(value))

    def refresh(self):
        v = self.controller.view()
        for prop in ("icons", "folder_icons"):
            if prop not in self.cache:
                setattr(self.window, prop, self.models[prop][2])
                self.cache[prop] = True
            self._sync(prop, v[prop])

        if v["ghost"]:
            self._set("ghost", v["ghost"], self._struct)
        self._set("ghost_visible", bool(v["ghost"]))
        self._set("lifted", v["lifted"])
        # `swiping` must be set before `scroll`: it decides whether scroll animates.
        self._set("swiping", v["swiping"])
        self._set("scroll", v["scroll"])
        for name in ("page", "page_count", "library_progress", "edit", "dragging", "zone",
                     "folder_name", "renaming", "search_open", "toast", "wallpaper"):
            self._set(name, v[name])

        self._set("folder_open", bool(v["folder"]))
        for name, value in zip(("panel_x", "panel_y", "panel_width", "panel_height"), v["panel"]):
            self._set(name, value)

        entries = lambda rows: slint.ListModel(
            [self.ns.MenuEntry(label=label, danger=danger) for label, danger in rows])
        menu = v["menu"]
        self._set("menu_open", bool(menu))
        if menu:
            self._set("menu_entries", [(l, d) for l, _, d in menu["entries"]], entries)
            self._set("menu_x", menu["x"])
            self._set("menu_y", menu["y"])
        dialog = v["dialog"]
        self._set("dialog_open", bool(dialog))
        if dialog:
            self._set("dialog_title", dialog["title"])
            self._set("dialog_message", dialog["message"])
            self._set("dialog_buttons", [(l, d) for l, _, d in dialog["buttons"]], entries)

        app = v["launched"]
        if app:                                  # keep the old values while closing
            self._set("app_name", APPS[app].name)
            self._set("app_image", app, self.images.__getitem__)
            self._set("app_x", v["launch_origin"][0])
            self._set("app_y", v["launch_origin"][1])
        self._set("app_open", bool(app))

        self._set("results", v["results"], lambda ids: slint.ListModel(
            [self.ns.Result(name=APPS[i].name, image=self.images[i]) for i in ids]))
        self._set("clock", datetime.datetime.now().strftime("%H:%M"))
