"""CIE 1931 2° standard-observer chromaticity plot."""
import csv
import math
import tkinter as tk
from pathlib import Path
from tkinter import ttk


def load_locus():
    with Path(__file__).with_name("cie1931_xy.csv").open(encoding="ascii", newline="") as stream:
        return tuple((int(row["wavelength_nm"]), float(row["x"]), float(row["y"]))
                     for row in csv.DictReader(stream))


def valid_xy(x: float, y: float) -> bool:
    return math.isfinite(x) and math.isfinite(y) and x >= 0 and y >= 0 and x + y <= 1


def screen_color(x: float, y: float) -> str:
    z = 1 - x - y
    rgb = (3.2406*x - 1.5372*y - 0.4986*z,
           -0.9689*x + 1.8758*y + 0.0415*z,
           0.0557*x - 0.2040*y + 1.0570*z)
    peak = max(rgb)
    values = [round(255 * max(0, channel / peak) ** (1 / 2.2)) for channel in rgb]
    return "#{:02x}{:02x}{:02x}".format(*values)


class ChromaticityChart(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.locus = load_locus()
        self.point = None
        self.plot = None
        self.demo_timer = None
        self.phase = 0
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 8))
        labels = ttk.Frame(header)
        labels.pack(side="left")
        ttk.Label(labels, text="CIE 1931 x,y · 2° standard observer",
                  style="Name.TLabel").pack(anchor="w")
        self.readout = tk.StringVar(value="Waiting for decoded device coordinates")
        ttk.Label(labels, textvariable=self.readout).pack(anchor="w", pady=(4, 0))
        self.demo = ttk.Button(header, text="Simulate readings", command=self.toggle_demo)
        self.demo.pack(side="right")
        self.canvas = tk.Canvas(self, background="white", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.redraw)

    def set_measurement(self, x: float, y: float) -> bool:
        """Display a decoded x,y pair from one instrument reading."""
        if not valid_xy(x, y):
            return False
        self.stop_demo()
        self.show_point(x, y, "Device")
        return True

    def show_point(self, x: float, y: float, source: str):
        self.point = (x, y)
        self.readout.set(f"{source}  ·  x {x:.4f}  ·  y {y:.4f}")
        self.draw_marker()

    def stop_demo(self):
        if self.demo_timer is not None:
            self.after_cancel(self.demo_timer)
            self.demo_timer = None
        self.demo.configure(text="Simulate readings")

    def toggle_demo(self):
        if self.demo_timer is None:
            self.demo.configure(text="Stop simulation")
            self.phase = 0
            self.advance_demo()
        else:
            self.stop_demo()
            self.point = None
            self.readout.set("Waiting for decoded device coordinates")
            self.draw_marker()

    def advance_demo(self):
        self.phase += 0.12
        x = 0.36 + 0.075 * math.cos(self.phase)
        y = 0.36 + 0.055 * math.sin(self.phase)
        self.show_point(x, y, "Simulation")
        self.demo_timer = self.after(150, self.advance_demo)

    def project(self, x, y):
        left, bottom, scale = self.plot
        return left + x * scale, bottom - y * scale

    def redraw(self, event):
        canvas = self.canvas
        canvas.delete("all")
        scale = min((event.width - 100) / 0.82, (event.height - 72) / 0.9)
        if scale <= 0:
            self.plot = None
            return
        self.plot = ((event.width - 0.8 * scale) / 2,
                     (event.height + 0.9 * scale) / 2 - 8, scale)
        for i in range(9):
            x = i / 10
            start = self.project(x, 0)
            canvas.create_line(*start, *self.project(x, 0.9), fill="#dbe6ef")
            canvas.create_text(start[0], start[1] + 7, text=f"{x:.1f}", anchor="n", fill="#496379")
        for i in range(10):
            y = i / 10
            start = self.project(0, y)
            canvas.create_line(*start, *self.project(0.8, y), fill="#dbe6ef")
            canvas.create_text(start[0] - 7, start[1], text=f"{y:.1f}", anchor="e", fill="#496379")

        canvas.create_text(*self.project(0.4, -25 / scale), text="x", fill="#152b40")
        canvas.create_text(*self.project(-37 / scale, 0.45), text="y", fill="#152b40")
        points = [coordinate for _, x, y in self.locus for coordinate in self.project(x, y)]
        canvas.create_polygon(*points, fill="#eef6fb", stipple="gray50")
        for (_, x, y), (_, end_x, end_y) in zip(self.locus, self.locus[1:]):
            canvas.create_line(*self.project(x, y), *self.project(end_x, end_y),
                               fill=screen_color(x, y), width=3)
        canvas.create_line(*points[-2:], *points[:2], fill="#922168", width=2)
        labels = {460: (-7, 10), 480: (-9, 0), 500: (-11, 0), 520: (-9, -9),
                  540: (0, -12), 560: (9, -8), 580: (12, -6), 600: (10, -7),
                  620: (12, -5)}
        for nm, x, y in self.locus:
            if nm in labels:
                px, py = self.project(x, y)
                dx, dy = labels[nm]
                anchor = "e" if dx < 0 else "w" if dx > 0 else "center"
                canvas.create_text(px + dx, py + dy, text=str(nm), anchor=anchor, fill="#496379")
        canvas.create_text(*self.project(0.74, 0.84), text="Wavelength (nm)", anchor="e", fill="#496379")
        self.draw_marker()

    def draw_marker(self):
        canvas = self.canvas
        canvas.delete("measurement")
        if self.point is None or self.plot is None:
            return
        x, y = self.point
        if x > 0.8 or y > 0.9:
            return
        px, py = self.project(x, y)
        for coords in ((px - 12, py, px + 12, py), (px, py - 12, px, py + 12)):
            canvas.create_line(*coords, fill="white", width=4, tags="measurement")
            canvas.create_line(*coords, fill="#152b40", width=2, tags="measurement")
        canvas.create_oval(px - 5, py - 5, px + 5, py + 5, fill="#152b40",
                           outline="white", width=2, tags="measurement")

    def destroy(self):
        self.stop_demo()
        super().destroy()
