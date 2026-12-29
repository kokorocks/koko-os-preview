"""Gesture and layout tests. No window needed:  python -m unittest"""
import unittest

from launcher.controller import Controller
from launcher.geometry import CLEAR_NOTES, NOTE_H, NOTE_STEP, NOTE_TOP, centre, dock_box, home_box
from launcher.model import Layout


class Phone:
    """A controller plus a fake clock and a finger."""

    def __init__(self):
        self.c = Controller(Layout())
        self.now = 0.0
        self.c.incoming_sent = True
        self.wait(0.1)

    def wait(self, seconds):
        end = self.now + seconds
        while self.now < end:
            self.now += 0.016
            self.c.tick(self.now)

    def drag(self, a, b, hold=0.0, rest=0.0, steps=8):
        self.c.down(*a, self.now)
        self.wait(hold)
        for i in range(1, steps + 1):
            self.now += 0.012
            self.c.move(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps, self.now)
            self.c.tick(self.now)
        self.wait(rest)
        self.c.up(*b, self.now)
        self.wait(0.6)

    def tap(self, point, hold=0.02):
        self.c.down(*point, self.now)
        self.wait(hold)
        self.c.up(*point, self.now)
        self.wait(0.6)

    def second_page(self):
        self.drag((350, 380), (40, 380))


def cell(col, row):
    return centre(home_box((col, row), (1, 1), "square"))


class Gestures(unittest.TestCase):
    def test_swipe_changes_page(self):
        p = Phone()
        p.second_page()
        self.assertEqual(p.c.page, 1)

    def test_swipe_up_opens_drawer_and_down_closes_it(self):
        p = Phone()
        p.drag((200, 600), (200, 150))
        self.assertTrue(p.c.drawer_open)
        p.drag((200, 200), (200, 600))
        self.assertFalse(p.c.drawer_open)

    def test_swipe_down_opens_shade(self):
        p = Phone()
        p.drag((200, 300), (200, 640))
        self.assertTrue(p.c.shade_open)

    def test_tap_opens_app_and_nav_swipe_goes_home(self):
        p = Phone()
        p.second_page()
        p.tap(cell(3, 0))
        self.assertEqual(p.c.launched, "clock")
        p.drag((195, 791), (195, 550), steps=6)
        self.assertIsNone(p.c.launched)

    def test_swipe_up_and_pause_opens_recent_apps(self):
        p = Phone()
        p.second_page()
        p.tap(cell(3, 0))
        p.drag((195, 791), (195, 620), rest=0.4)
        self.assertTrue(p.c.overview_open)
        self.assertEqual(p.c.recents, ["clock"])

    def test_edge_swipe_is_back(self):
        p = Phone()
        p.second_page()
        p.tap(cell(3, 0))
        p.drag((3, 420), (130, 420))
        self.assertIsNone(p.c.launched)


class Moving(unittest.TestCase):
    def setUp(self):
        self.p = Phone()
        self.p.second_page()
        self.lay = self.p.c.layout
        self.first = next(i for i, c in self.lay.pages[1].items() if c == (0, 0))
        self.second = next(i for i, c in self.lay.pages[1].items() if c == (1, 0))

    def test_drop_on_icon_makes_a_folder(self):
        self.p.drag(cell(0, 0), cell(1, 0), hold=0.45, rest=0.3)
        where = self.lay.locate(self.first)
        self.assertIn(where, self.lay.folders)
        self.assertEqual(self.lay.locate(self.second), where)

    def test_drop_beside_icon_pushes_it_away(self):
        x, y = cell(1, 0)
        self.p.drag(cell(0, 0), (x + 36, y), hold=0.45, rest=0.4)
        self.assertEqual(self.lay.pages[1][self.first], (1, 0))
        self.assertNotEqual(self.lay.pages[1][self.second], (1, 0))

    def test_drop_on_dock(self):
        self.lay.take(self.lay.dock[-1])
        target = centre(dock_box(4, 5))
        self.p.drag(cell(0, 0), target, hold=0.45, rest=0.4)
        self.assertEqual(self.lay.locate(self.first), "dock")

    def test_top_row_drag_does_not_hit_remove_zone(self):
        self.p.drag(cell(0, 0), cell(0, 3), hold=0.45, rest=0.4)
        self.assertEqual(self.lay.pages[1][self.first], (0, 3))

    def test_long_press_shows_menu(self):
        self.p.tap(cell(0, 0), hold=0.5)
        self.assertEqual(self.p.c.menu["item"], self.first)

    def test_system_apps_can_only_be_removed(self):
        self.p.drag(cell(3, 0), (300, 40), hold=0.45, rest=0.1)    # Clock
        self.assertIsNone(self.p.c.dialog)
        self.assertIsNone(self.lay.locate("clock"))
        self.assertNotIn("clock", self.lay.uninstalled)

    def test_reset_asks_first(self):
        before = self.lay.to_dict()
        self.p.c._home_menu(100, 400)
        self.p.c.menu_select(3)
        self.assertEqual(self.lay.to_dict(), before)
        self.assertIsNotNone(self.p.c.dialog)


class Notifications(unittest.TestCase):
    def setUp(self):
        self.p = Phone()
        self.p.drag((200, 300), (200, 640))
        self.count = len(self.p.c.notes)

    def row(self, i):
        return NOTE_TOP + i * NOTE_STEP + NOTE_H / 2

    def test_swipe_dismisses(self):
        self.p.drag((100, self.row(0)), (380, self.row(0)))
        self.assertEqual(len(self.p.c.notes), self.count - 1)

    def test_tap_expands_a_stack(self):
        stacked = len(self.p.c.notes[0]["texts"])
        self.p.tap((195, self.row(0)))
        self.assertEqual(len(self.p.c.notes), self.count + stacked - 1)

    def test_clear_all(self):
        x, y, w, h = CLEAR_NOTES
        self.p.tap((x + w / 2, y + h / 2))
        self.p.wait(1.0)
        self.assertEqual(self.p.c.notes, [])


if __name__ == "__main__":
    unittest.main()
