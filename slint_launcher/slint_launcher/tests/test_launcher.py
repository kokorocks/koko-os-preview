"""Headless tests: drive the Controller with fake pointer events (no window needed)."""
import unittest

from launcher import controller as C
from launcher.model import PAGE_SIZE, Layout


def centre(pos):
    return pos[0] + C.ICON / 2, pos[1] + C.ICON / 2


def cell(i):
    return centre(C.grid_pos(i))


class Base(unittest.TestCase):
    def setUp(self):
        self.c = C.Controller(Layout())
        self.t = 0.0

    def wait(self, seconds):
        end = self.t + seconds
        while self.t < end:
            self.t += 0.03
            self.c.tick(self.t)

    def tap(self, x, y):
        self.c.down(x, y, self.t)
        self.wait(0.05)
        self.c.up(x, y, self.t)

    def hold_and_drag(self, start, end, rest=0.5):
        self.c.down(*start, self.t)
        self.wait(0.6)
        self.c.move(*end, self.t)
        self.wait(rest)
        self.c.up(*end, self.t)

    @property
    def page0(self):
        return self.c.layout.pages[0]


class Dragging(Base):
    def test_icons_move_aside(self):
        x, y = cell(0)
        self.hold_and_drag(cell(3), (x - 30, y))
        self.assertEqual(self.page0[:4], ["clock", "camera", "photos", "calendar"])

    def test_preview_updates_before_release(self):
        self.c.down(*cell(3), self.t)
        self.wait(0.6)
        x, y = cell(0)
        self.c.move(x - 30, y, self.t)
        self.wait(0.5)
        camera = next(i for i in self.c.view()["icons"] if i["key"] == "camera")
        self.assertEqual((camera["x"], camera["y"]), C.grid_pos(1))

    def test_drop_on_app_makes_folder(self):
        self.hold_and_drag(cell(0), cell(1))
        fid = self.page0[0]
        self.assertEqual(self.c.layout.folders[fid]["items"], ["photos", "camera"])

    def test_drag_out_of_folder_dissolves_it(self):
        self.hold_and_drag(cell(0), cell(1))
        fid = self.page0[0]
        self.tap(*cell(0))
        self.assertEqual(self.c.folder, fid)
        start = centre(C.folder_pos(1, 2))
        self.c.down(*start, self.t)
        self.wait(0.6)
        self.c.move(195, 640, self.t)
        self.wait(0.5)
        self.assertIsNone(self.c.folder)
        self.c.up(195, 640, self.t)
        self.assertNotIn(fid, self.c.layout.folders)
        self.assertEqual(self.page0[0], "photos")
        self.assertEqual(self.page0[-1], "camera")

    def test_edge_hover_changes_page(self):
        self.hold_and_drag(cell(0), (385, 300), rest=0.7)
        self.assertEqual(self.c.page, 1)
        self.assertIn("camera", self.c.layout.pages[1])

    def test_full_dock_refuses_reorder_drop(self):
        dock_gap = (8, C.DOCK_ICON_Y + 30)
        self.hold_and_drag(cell(0), dock_gap)
        self.assertEqual(len(self.c.layout.dock), 4)
        self.assertIn("camera", self.page0)

    def test_lift_without_moving_changes_nothing(self):
        self.c.edit = True
        before = self.c.layout.to_dict()
        self.c.down(*cell(10), self.t)           # the Utilities folder
        self.wait(0.3)
        self.c.up(*cell(10), self.t)
        self.assertEqual(self.c.layout.to_dict(), before)
        self.assertEqual(self.c.folder, "f1")


class MenusAndRemoval(Base):
    def test_long_press_opens_menu_then_remove(self):
        self.c.down(*cell(0), self.t)
        self.wait(0.6)
        self.c.up(*cell(0), self.t)
        labels = [e[0] for e in self.c.menu["entries"]]
        self.assertIn("Remove from Home Screen", labels)
        self.assertNotIn("Delete App", labels)   # Camera is a system app
        self.c.menu_select(labels.index("Remove from Home Screen"))
        self.assertFalse(self.c.layout.on_home("camera"))
        self.assertIn("camera", self.c.layout.installed())

    def test_delete_needs_confirmation(self):
        self.c.confirm_delete("maps")
        self.assertNotIn("maps", self.c.layout.deleted)
        self.c.dialog_select(0)
        self.assertIn("maps", self.c.layout.deleted)

    def test_holding_wallpaper_enters_edit_mode(self):
        self.c.down(195, 610, self.t)
        self.wait(0.6)
        self.c.up(195, 610, self.t)
        self.assertTrue(self.c.edit)


class Model(unittest.TestCase):
    def test_overflow_goes_to_next_page(self):
        layout = Layout()
        apps = layout.installed()
        layout.load({"pages": [apps[:PAGE_SIZE], apps[PAGE_SIZE:]]})
        layout.put(layout.pages[1].pop(), 0, 0)
        layout.normalize()
        self.assertEqual(len(layout.pages[0]), PAGE_SIZE)

    def test_save_load_round_trip(self):
        layout = Layout()
        layout.merge("camera", "photos")
        self.assertEqual(Layout(layout.to_dict()).to_dict(), layout.to_dict())


if __name__ == "__main__":
    unittest.main()
