"""Connects the Controller to the Slint window."""
import datetime
import sys
import time
from pathlib import Path

import slint

from .apps import APPS
from .controller import Controller
from .frost import Frost
from .model import Layout

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
LISTS = {"icons": "_tile", "folder_icons": "_tile", "drawer_icons": "_tile",
         "notes": "_note", "cards": "_card"}


def load_ui():
    """Compile the .slint files, printing the real errors if that fails."""
    try:
        return slint.load_file(str(ROOT / "ui" / "main.slint"))
    except slint.CompileError as error:
        print("Slint could not compile the UI:", file=sys.stderr)
        for d in error.args[1]:
            print(f"  {d.source_file}:{d.line_number}: {d.message}", file=sys.stderr)
        raise SystemExit(1)


class App:
    def __init__(self, save_path: Path):
        self.ns = load_ui()
        self.window = self.ns.Launcher()
        self.images = {i: slint.Image.load_from_path(str(ASSETS / "icons" / f"{a.icon}.svg"))
                       for i, a in APPS.items()}
        self.blank = slint.Image()
        self.frost = Frost(ASSETS)
        layout = Layout.from_file(save_path)
        self.controller = Controller(layout, save=lambda: layout.save(save_path))
        self.controller.tick(time.monotonic())
        self.models = {name: ([], [], slint.ListModel([])) for name in LISTS}
        for name, (_, _, model) in self.models.items():
            setattr(self.window, name, model)
        self.cache = {}
        # Slint doesn't keep Python models alive, so we have to (or they empty out)
        self.minis, self.kept = {}, {}
        self.wallpaper_index = None
        self.covered = False
        self.drawn = 0.0
        self._connect()
        self.refresh()
        self.timer = slint.Timer()
        self.timer.start(slint.TimerMode.Repeated, datetime.timedelta(milliseconds=15), self._tick)

    def run(self):
        self.window.run()

    # ---- events ---------------------------------------------------------------
    def _connect(self):
        w, c, clock = self.window, self.controller, time.monotonic

        def on(fn):
            def handler(*args):
                fn(*args)
                self.refresh()
            return handler

        def move(x, y):
            c.move(x, y, clock())
            if clock() - self.drawn > 0.012:       # fast mice: don't redraw 1000 times a second
                self.refresh()

        w.pointer_down = on(lambda x, y: c.down(x, y, clock()))
        w.pointer_move = move
        w.pointer_up = on(lambda x, y: c.up(x, y, clock()))
        w.pointer_cancel = on(c.cancel)
        w.secondary = on(lambda x, y: c.secondary(x, y, clock()))
        w.wheel = on(c.wheel)
        w.menu_selected = on(lambda i: c.menu_select(int(i)))     # 1.9 passes floats
        w.menu_dismissed = on(lambda: setattr(c, "menu", None))
        w.dialog_selected = on(lambda i: c.dialog_select(int(i)))
        w.search = on(c.search)
        w.search_submit = on(c.submit_search)
        w.rename = on(c.rename)
        w.key = on(lambda k: c.back() if k == "back" else c.step_page(-1 if k == "left" else 1))

    def _busy(self):
        c = self.controller
        springs = [c.scroll, c.dscroll, c.lscroll, c.ovscroll, c.cardlift, *c.appbox, *c.springs.values()]
        return bool(c.press) or any(s.moving for s in springs) or any(
            n["dx"].moving or n["leave_at"] is not None for n in c.notes)

    def _tick(self):
        busy = self._busy()
        self.controller.tick(time.monotonic())
        if busy or self._busy() or time.monotonic() - self.drawn > 0.25:
            self.refresh()

    # ---- drawing --------------------------------------------------------------
    def _tile(self, d):
        fields = {k: v for k, v in d.items() if k not in ("key", "item", "mini")}
        return self.ns.IconData(**fields, image=self.images.get(d["item"], self.blank),
                                mini=self._mini(d["mini"]))

    def _mini(self, apps):
        if apps not in self.minis:
            self.minis[apps] = slint.ListModel([self.images[i] for i in apps])
        return self.minis[apps]

    def _colour(self, text):
        return slint.Color(text) if hasattr(slint, "Color") else text

    def _note(self, d):
        fields = {k: v for k, v in d.items() if k not in ("key", "item", "color")}
        return self.ns.NoteData(**fields, image=self.images[d["item"]], color=self._colour(d["color"]))

    def _card(self, d):
        fields = {k: v for k, v in d.items() if k not in ("key", "item", "color")}
        return self.ns.CardData(**fields, image=self.images[d["item"]], color=self._colour(d["color"]))

    def _sync(self, name, rows):
        """Update rows in place (matched by key) so Slint can animate them."""
        keys, data, model = self.models[name]
        build = getattr(self, LISTS[name])
        wanted = {r["key"]: r for r in rows}
        for i in reversed(range(len(keys))):
            if keys[i] not in wanted:
                del keys[i], data[i], model[i]
        for i, key in enumerate(keys):
            if data[i] != wanted[key]:
                data[i] = wanted[key]
                model.set_row_data(i, build(wanted[key]))
        for key, row in wanted.items():
            if key not in keys:
                keys.append(key)
                data.append(row)
                model.append(build(row))

    def _set(self, name, value, build=None):
        if name not in self.cache or self.cache[name] != value:
            self.cache[name] = value
            self.kept[name] = build(value) if build else value
            setattr(self.window, name, self.kept[name])

    def _entries(self, rows):
        return slint.ListModel([self.ns.MenuEntry(label=l, danger=d) for l, d in rows])

    def refresh(self):
        self.drawn = time.monotonic()
        v = self.controller.view()

        if v["wallpaper"] != self.wallpaper_index:
            self.wallpaper_index = v["wallpaper"]
            sharp, soft = self.frost.wallpaper(v["wallpaper"])
            self.window.wallpaper = slint.Image.load_from_path(str(sharp))
            self.window.wallpaper_blur = slint.Image.load_from_path(str(soft))
            self.covered = False
        covered = bool(v["dialog"]) or any(
            v[k] > 0 for k in ("folder_p", "drawer_p", "shade_p", "overview_p", "sheet_p", "menu_p"))
        if covered and not self.covered:
            self.window.backdrop = slint.Image.load_from_path(str(self.frost.backdrop(v)))
        self.covered = covered

        for name in LISTS:
            self._sync(name, v[name])
        for name in ("shift", "scroll", "page_now", "page_count", "folder_title", "folder_p",
                     "folder_ready", "drawer_p", "drawer_scroll", "drawer_focus", "drawer_open",
                     "query", "shade_p", "brightness", "overview_p", "headsup_p", "menu_p",
                     "sheet_p", "sheet_top", "dragging", "can_uninstall", "zone", "toast", "toast_p", "back_p",
                     "back_y", "back_right"):
            self._set(name, v[name])
        self._set("note_count", v["dot_count"])
        for name, value in zip(("panel_x", "panel_y", "panel_w", "panel_h"), v["panel"]):
            self._set(name, value)
        self._set("toggles", v["toggles"], lambda t: slint.ListModel(list(t)))
        self._set("sheet_rows", v["sheet_rows"], lambda rows: slint.ListModel(
            [self.ns.SheetRow(name=n, size=s) for n, s in rows]))

        if v["ghost"]:
            self._set("ghost", v["ghost"], self._tile)
        self._set("has_ghost", bool(v["ghost"]))
        self._set("has_outline", bool(v["outline"]))
        if v["outline"]:
            for name, value in zip(("outline_x", "outline_y", "outline_w", "outline_h"), v["outline"]):
                self._set(name, value)
        if v["headsup"]:
            self._set("headsup", v["headsup"], self._note)

        menu = v["menu"]
        self._set("menu_active", bool(menu))
        if menu:
            self._set("menu_entries", [(l, d) for l, _, d in menu["entries"]], self._entries)
            self._set("menu_x", menu["x"])
            self._set("menu_y", menu["y"])
        dialog = v["dialog"]
        self._set("dialog_open", bool(dialog))
        if dialog:
            self._set("dialog_title", dialog["title"])
            self._set("dialog_message", dialog["message"])
            self._set("dialog_buttons", [(l, d) for l, _, d in dialog["buttons"]], self._entries)

        app = v["app"]
        if app:
            self._set("app_name", app["name"])
            self._set("app_image", app["item"], self.images.__getitem__)
            self._set("app_color", app["color"], self._colour)
            for name, value in zip(("app_x", "app_y", "app_w", "app_h"), app["box"]):
                self._set(name, value)
            self._set("app_radius", app["radius"])
            self._set("app_alpha", app["alpha"])
        self._set("app_visible", bool(app))

        now = datetime.datetime.now()
        self._set("hour", now.strftime("%H"))
        self._set("minute", now.strftime("%M"))
        self._set("date", f"{now:%a, %b} {now.day}")
