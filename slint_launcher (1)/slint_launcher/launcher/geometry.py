"""Where things are on the 390 x 800 screen."""
import math

from .model import COLS

W, H = 390, 800
ICON = 58
GRID_X, GRID_Y, CELL_W, CELL_H = 15, 50, 90, 97
DOCK_Y, DOCK_SLOT, DOCK_TOP = 664, 72, 652
SEARCH_PILL = (20, 734, 350, 44)
NAV_TOP = 782                          # bottom gesture strip
EDGE_BACK = 16
STATUS_H = 34
ZONE_BOTTOM = 72                       # drag here to remove / uninstall
PANEL_X, PANEL_W, FCELL_W, FCELL_H = 25, 340, 82, 96
DRAWER_TOP, DRAWER_ROW = 110, 96
CARD_W, CARD_H, CARD_Y, CARD_STEP = 260, 500, 128, 276
NOTE_X, NOTE_W, NOTE_H, NOTE_STEP, NOTE_TOP, NOTE_BOTTOM = 16, 358, 74, 90, 248, 678
TOGGLES = ("wifi", "bluetooth", "torch", "dnd")
BRIGHTNESS = (22, 192, 346, 40)
CLEAR_NOTES = (167, 692, 56, 56)
CLEAR_RECENTS = (135, 672, 120, 40)
PLAYER_BAR = 64                        # ui/tile.slint uses the same numbers
WAVE_LEFT, WAVE_RIGHT = 120, 58
FULL = (0.0, 0.0, float(W), float(H))


def home_box(cell, span, shape):
    x, y = GRID_X + cell[0] * CELL_W, GRID_Y + cell[1] * CELL_H
    if shape in ("square", "folder"):
        return x + (CELL_W - ICON) / 2, y + 12, ICON, ICON
    if shape == "circle":
        return x + 10, y + 15, 70, 70
    if shape == "pill":
        return x + 7, y + 18, span[0] * CELL_W - 14, 64
    return x + 7, y + 7, span[0] * CELL_W - 14, span[1] * CELL_H - 14


def dock_box(i, n):
    left = (W - n * DOCK_SLOT) / 2
    return left + i * DOCK_SLOT + (DOCK_SLOT - ICON) / 2, DOCK_Y, ICON, ICON


def panel_rect(count):
    h = max(1, math.ceil(count / COLS)) * FCELL_H + 24
    return PANEL_X, max(190, (H - h) / 2), PANEL_W, h


def folder_box(i, count):
    px, py, pw, _ = panel_rect(count)
    left = px + (pw - COLS * FCELL_W) / 2
    return left + (i % COLS) * FCELL_W + (FCELL_W - ICON) / 2, py + 18 + (i // COLS) * FCELL_H, ICON, ICON


def drawer_box(i):
    """In drawer content coordinates (0 = top of the scrolling grid)."""
    return GRID_X + (i % COLS) * CELL_W + (CELL_W - ICON) / 2, 10 + (i // COLS) * DRAWER_ROW, ICON, ICON


def toggle_box(i):
    return 33 + i * 89, 112, 56, 56


def inside(x, y, box):
    bx, by, w, h = box
    return bx <= x <= bx + w and by <= y <= by + h


def centre(box):
    return box[0] + box[2] / 2, box[1] + box[3] / 2


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_box(a, b, t):
    return tuple(lerp(p, q, t) for p, q in zip(a, b))


def over_item(x, y, box):
    """Like inside(), but generous around small icons and their labels."""
    bx, by, w, h = box
    if w <= 72:
        return inside(x, y, (bx - 10, by - 8, w + 20, h + 28))
    return inside(x, y, box)
