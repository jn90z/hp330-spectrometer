"""Launch the HP330 desktop readback viewer with python -m hp330."""
import argparse
import csv
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .chromaticity import ChromaticityChart
from .live import LiveReadback
from .readback import Readback, demo_readback, export_spectrum, load_readback


class Viewer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.readback = None
        self.trace = None
        root.title("HP330 Readback Viewer")
        root.geometry("1060x730")
        root.minsize(680, 500)
        root.configure(background="#eef3f7")

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#eef3f7")
        style.configure("TLabel", background="#eef3f7", foreground="#152b40")
        style.configure("Title.TLabel", font=("Segoe UI", 21, "bold"))
        style.configure("Name.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("TButton", padding=(12, 7))
        style.configure("Treeview", rowheight=27)

        layout = ttk.Frame(root, padding=18)
        layout.pack(fill="both", expand=True)
        toolbar = ttk.Frame(layout)
        toolbar.pack(fill="x", pady=(0, 15))
        ttk.Label(toolbar, text="HP330 Readback Viewer", style="Title.TLabel").pack(side="left")
        ttk.Button(toolbar, text="Load demo", command=self.load_demo).pack(side="right")
        ttk.Button(toolbar, text="Open CSV…", command=self.open_file).pack(side="right", padx=8)

        self.filename = tk.StringVar(value="")
        self.summary = tk.StringVar(value="")
        ttk.Label(layout, textvariable=self.filename, style="Name.TLabel").pack(anchor="w")
        ttk.Label(layout, textvariable=self.summary).pack(anchor="w", pady=(3, 12))
        self.tabs = ttk.Notebook(layout)
        self.tabs.pack(fill="both", expand=True)
        self.live = LiveReadback(self.tabs)
        self.tabs.add(self.live, text="Live USB")
        self.chromaticity = ChromaticityChart(self.tabs)
        self.tabs.add(self.chromaticity, text="CIE Chromaticity")

        spectrum_tab = ttk.Frame(self.tabs, padding=12)
        records_tab = ttk.Frame(self.tabs, padding=12)
        source_tab = ttk.Frame(self.tabs, padding=12)
        self.spectrum_tab = spectrum_tab
        self.tabs.add(spectrum_tab, text="Spectrum")
        self.tabs.add(records_tab, text="Measurement records")
        self.tabs.add(source_tab, text="Source CSV")

        actions = ttk.Frame(spectrum_tab)
        actions.pack(fill="x", pady=(0, 8))
        self.cursor = tk.StringVar(value="")
        ttk.Label(actions, textvariable=self.cursor).pack(side="left")
        self.save = ttk.Button(actions, text="Export spectrum…", command=self.save_spectrum, state="disabled")
        self.save.pack(side="right")
        self.chart = tk.Canvas(spectrum_tab, background="white", highlightthickness=0)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", self.draw)
        self.chart.bind("<Motion>", self.inspect)
        self.chart.bind("<Leave>", lambda _: self.clear_cursor())

        self.table = ttk.Treeview(records_tab, columns=("field", "value"), show="headings")
        self.table.heading("field", text="Field")
        self.table.heading("value", text="Value / remaining columns")
        self.table.column("field", width=220, minwidth=100)
        self.table.column("value", width=550, minwidth=100)
        records_scroll = ttk.Scrollbar(records_tab, command=self.table.yview)
        self.table.configure(yscrollcommand=records_scroll.set)
        records_scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

        self.source = tk.Text(source_tab, wrap="none", state="disabled", undo=False,
                              highlightthickness=0, padx=8, pady=8)
        vertical = ttk.Scrollbar(source_tab, command=self.source.yview)
        horizontal = ttk.Scrollbar(source_tab, orient="horizontal", command=self.source.xview)
        self.source.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        source_tab.columnconfigure(0, weight=1)
        source_tab.rowconfigure(0, weight=1)
        self.source.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        root.bind("<Control-o>", lambda _: self.open_file())

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("CSV and text exports", "*.csv *.txt"), ("All files", "*")])
        if path:
            self.load_file(Path(path))

    def load_file(self, path: Path):
        try:
            readback = load_readback(path)
        except (OSError, UnicodeError, ValueError, csv.Error) as error:
            messagebox.showerror("Cannot open readback", str(error), parent=self.root)
            return
        self.show_readback(readback, path.name)

    def load_demo(self):
        self.show_readback(demo_readback(), "Synthetic demo")

    def show_readback(self, readback: Readback, name: str):
        self.readback = readback
        self.tabs.select(self.spectrum_tab)
        self.filename.set(name)
        count = len(readback.spectrum)
        if count:
            summary = f"{count} of 401 wavelengths · 380–780 nm · {len(readback.records)} other records"
        else:
            summary = f"No spectrum recognized · {len(readback.records)} records available for inspection"
        self.summary.set(summary)
        self.save.configure(state="normal" if count else "disabled")
        self.table.delete(*self.table.get_children())
        for field, *values in readback.records:
            self.table.insert("", "end", values=(field, "  |  ".join(values)))
        self.source.configure(state="normal")
        self.source.delete("1.0", "end")
        self.source.insert("1.0", readback.source)
        self.source.configure(state="disabled")
        self.draw()

    def save_spectrum(self):
        if self.readback is None or not self.readback.spectrum:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            initialfile="hp330-spectrum.csv",
                                            filetypes=[("CSV", "*.csv")])
        if path:
            try:
                export_spectrum(Path(path), self.readback.spectrum)
            except OSError as error:
                messagebox.showerror("Cannot export spectrum", str(error), parent=self.root)

    def draw(self, _event=None):
        self.chart.delete("all")
        self.trace = None
        self.cursor.set("")
        width, height = self.chart.winfo_width(), self.chart.winfo_height()
        if width < 150 or height < 120:
            return
        spectrum = self.readback.spectrum if self.readback else {}
        if not spectrum:
            self.chart.create_text(width / 2, height / 2, text="No spectral samples to display",
                                   fill="#496379", font=("Segoe UI", 12))
            return
        left, top, right, bottom = 83, 28, width - 24, height - 57
        low = min(0, min(spectrum.values()))
        high = max(0, max(spectrum.values()))
        if low == high:
            high = 1
        for step in range(6):
            y = bottom - (bottom - top) * step / 5
            self.chart.create_line(left, y, right, y, fill="#dbe6ef")
            tick = low * (1 - step / 5) + high * (step / 5)
            self.chart.create_text(left - 8, y, text=f"{tick:.4g}", anchor="e", fill="#496379")
        for nm in range(380, 781, 50):
            x = left + (nm - 380) / 400 * (right - left)
            self.chart.create_line(x, top, x, bottom, fill="#e8eff4")
            self.chart.create_text(x, bottom + 14, text=str(nm), fill="#496379")
        self.chart.create_text((left + right) / 2, bottom + 36, text="Wavelength (nm)", fill="#152b40")
        self.chart.create_text(16, (top + bottom) / 2, text="Exported value", angle=90, fill="#152b40")
        self.trace = {}
        previous = None
        scale = max(abs(low), abs(high))
        for nm, value in spectrum.items():
            x = left + (nm - 380) / 400 * (right - left)
            y = bottom - (value / scale - low / scale) / (high / scale - low / scale) * (bottom - top)
            if previous == nm - 1:
                self.chart.create_line(*self.trace[previous], x, y, fill="#007b83", width=2)
            if previous != nm - 1 and nm + 1 not in spectrum:
                self.chart.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#007b83", outline="")
            self.trace[nm] = (x, y)
            previous = nm

    def inspect(self, event):
        self.clear_cursor()
        if not self.trace:
            return
        nm = min(self.trace, key=lambda item: abs(self.trace[item][0] - event.x))
        x, y = self.trace[nm]
        if abs(x - event.x) <= 8:
            self.cursor.set(f"{nm} nm   ·   {self.readback.spectrum[nm]:.7g}")
            self.chart.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#007b83",
                                   outline="white", tags="cursor")

    def clear_cursor(self):
        self.chart.delete("cursor")
        self.cursor.set("")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="Path to a vendor CSV export")
    parser.add_argument("--demo", action="store_true", help="Open the synthetic example")
    args = parser.parse_args()
    root = tk.Tk()
    viewer = Viewer(root)
    if args.csv:
        viewer.load_file(args.csv)
    elif args.demo:
        viewer.load_demo()
    root.mainloop()


if __name__ == "__main__":
    main()
