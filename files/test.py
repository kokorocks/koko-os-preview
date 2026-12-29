import slint

ui = slint.load_file("grid.slint")


class App(ui.MainWindow):
    def __init__(self):
        super().__init__()
        self.size = 4
        self.active_folder = None
        self.data = [
            {"id": 1, "title": "Wide 2x1", "color": "#7aa2f7", "folder": False, "cs": 2, "rs": 1, "kids": []},
            {"id": 2, "title": "Tall 1x2", "color": "#9ece6a", "folder": False, "cs": 1, "rs": 2, "kids": []},
            {"id": 3, "title": "Apps", "color": "#bb9af7", "folder": True, "cs": 2, "rs": 1, "kids": ["Mail", "Docs", "Files"]},
            {"id": 4, "title": "Note", "color": "#e0af68", "folder": False, "cs": 1, "rs": 1, "kids": []},
        ]
        self.set_size = self.on_size
        self.click_tile = self.on_click
        self.take_out = self.on_take_out
        self.close_folder = self.on_close
        self.render()

    def render(self):
        taken, out, next_id = set(), [], 100
        for d in self.data:
            cs, rs = min(d["cs"], self.size), min(d["rs"], self.size)
            for r in range(self.size - rs + 1):
                for c in range(self.size - cs + 1):
                    cells = [(c + dc, r + dr) for dc in range(cs) for dr in range(rs)]
                    if not any(cell in taken for cell in cells):
                        taken.update(cells)
                        out.append(ui.Tile(
                            id=d["id"], title=d["title"], color=slint.Color(d["color"]),
                            is_folder=d["folder"], col=c, row=r, col_span=cs, row_span=rs,
                            children=slint.ListModel(d["kids"][:3]),
                        ))
                        break
                else:
                    continue
                break
        self.grid_size = self.size
        self.tiles = slint.ListModel(out)
        f = next((x for x in self.data if x["id"] == self.active_folder), None)
        if f:
            self.folder_title = f["title"]
            self.folder_items = slint.ListModel(f["kids"])

    def on_size(self, n):
        self.size = n
        self.render()

    def on_click(self, tid):
        f = next((x for x in self.data if x["id"] == tid and x["folder"]), None)
        if f:
            self.active_folder = f["id"]
            self.open_folder = True
            self.render()

    def on_close(self):
        self.open_folder = False
        self.active_folder = None

    def on_take_out(self, name):
        f = next((x for x in self.data if x["id"] == self.active_folder), None)
        if f and name in f["kids"]:
            f["kids"].remove(name)
            self.data.append({"id": len(self.data) + 10, "title": name, "color": "#f7768e", "folder": False, "cs": 1, "rs": 1, "kids": []})
            self.render()


if __name__ == "__main__":
    App().run()