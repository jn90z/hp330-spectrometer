"""Receive and inspect live serial bytes from an HP330."""
import tkinter as tk
from tkinter import filedialog, ttk

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None


def format_bytes(data: bytes, offset: int) -> str:
    lines = []
    for start in range(0, len(data), 16):
        row = data[start:start + 16]
        display = "".join(chr(byte) if 32 <= byte < 127 else "." for byte in row)
        lines.append(f"{offset + start:08X}  {row.hex(' ').upper():47}  |{display}|\n")
    return "".join(lines)


class LiveReadback(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.connection = None
        self.pending_poll = None
        self.received = 0
        self.capture = None

        settings = ttk.Frame(self)
        settings.pack(fill="x")
        ttk.Label(settings, text="COM port").grid(row=0, column=0, sticky="w")
        ttk.Label(settings, text="Baud").grid(row=0, column=1, sticky="w")
        ttk.Label(settings, text="Parity").grid(row=0, column=2, sticky="w")
        self.port = ttk.Combobox(settings, width=14)
        self.port.grid(row=1, column=0, padx=(0, 6))
        self.baud = ttk.Combobox(settings, width=8, values=("9600", "2400"))
        self.baud.set("9600")
        self.baud.grid(row=1, column=1, padx=(0, 6))
        self.parity = ttk.Combobox(settings, width=6, values=("None", "Even", "Odd"), state="readonly")
        self.parity.set("None")
        self.parity.grid(row=1, column=2, padx=(0, 6))
        self.refresh = ttk.Button(settings, text="Refresh", command=self.refresh_ports)
        self.refresh.grid(row=1, column=3, padx=(0, 6))
        self.connect = ttk.Button(settings, text="Connect", command=self.toggle_connection)
        self.connect.grid(row=1, column=4)

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=10)
        self.status = tk.StringVar(value="Select a port and connect to view incoming bytes.")
        ttk.Label(controls, textvariable=self.status, wraplength=400).pack(side="left")
        self.record = ttk.Button(controls, text="Record bytes…", command=self.toggle_capture, state="disabled")
        self.record.pack(side="right")
        self.output = tk.Text(self, wrap="none", state="disabled", font="TkFixedFont",
                              padx=8, pady=8, background="white", highlightthickness=0)
        scroll = ttk.Scrollbar(self, command=self.output.yview)
        self.output.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.output.pack(fill="both", expand=True)
        if serial is None:
            self.status.set("Install pyserial to enable live USB. Run py -m pip install -r requirements.txt.")
            self.connect.configure(state="disabled")
            self.refresh.configure(state="disabled")
        else:
            self.refresh_ports()

    def refresh_ports(self):
        try:
            ports = sorted(list_ports.comports(), key=lambda p: (p.vid != 0x0483 or p.pid != 0x5740, p.device))
        except OSError as error:
            self.status.set(f"Could not list ports. {error}")
            return
        self.port.configure(values=[p.device for p in ports])
        if not self.port.get() and ports:
            self.port.set(ports[0].device)

    def toggle_connection(self):
        if self.connection is not None:
            self.disconnect()
            return
        port = self.port.get().strip()
        try:
            baud = int(self.baud.get())
            if not port or baud <= 0:
                raise ValueError("Enter a COM port and a positive baud rate.")
            connection = serial.Serial(port=None, baudrate=baud, parity=self.parity.get()[0],
                                       timeout=0, bytesize=8, stopbits=1)
            connection.port = port
            connection.dtr = False
            connection.rts = False
            connection.open()
        except (OSError, ValueError) as error:
            self.status.set(f"Could not connect. {error}")
            return

        self.connection = connection
        self.received = 0
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")
        self.connect.configure(text="Disconnect")
        self.record.configure(state="normal")
        for widget in (self.port, self.baud, self.parity, self.refresh):
            widget.configure(state="disabled")
        self.status.set(f"{port} connected · Waiting for incoming bytes")
        self.pending_poll = self.after(30, self.poll)

    def poll(self):
        self.pending_poll = None
        try:
            data = self.connection.read(min(self.connection.in_waiting, 4096) or 1)
        except OSError as error:
            self.disconnect(f"Connection lost. {error}")
            return
        if data:
            capture_error = None
            if self.capture is not None:
                try:
                    self.capture.write(data)
                except OSError as error:
                    self.stop_capture()
                    capture_error = error
            self.output.configure(state="normal")
            self.output.insert("end", format_bytes(data, self.received))
            lines = int(self.output.index("end-1c").split(".")[0])
            if lines > 2001:
                self.output.delete("1.0", f"{lines - 2000}.0")
            self.output.see("end")
            self.output.configure(state="disabled")
            self.received += len(data)
            if capture_error is not None:
                self.status.set(f"Recording failed. {capture_error}")
            elif not self.status.get().startswith("Recording failed."):
                self.status.set(f"{self.connection.port} connected · {self.received:,} bytes received")
        self.pending_poll = self.after(30, self.poll)

    def toggle_capture(self):
        if self.capture is not None:
            error = self.stop_capture()
            if error:
                self.status.set(f"Recording failed. {error}")
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".bin",
                                            filetypes=[("Binary capture", "*.bin"), ("All files", "*")])
        if not path or self.connection is None:
            return
        try:
            self.capture = open(path, "wb")
        except OSError as error:
            self.status.set(f"Recording failed. {error}")
            return
        self.status.set(f"{self.connection.port} connected · Recording")
        self.record.configure(text="Stop recording")

    def stop_capture(self):
        error = None
        if self.capture is not None:
            try:
                self.capture.close()
            except OSError as close_error:
                error = close_error
            self.capture = None
            self.record.configure(text="Record bytes…")
        return error

    def disconnect(self, message="Disconnected"):
        if self.pending_poll is not None:
            self.after_cancel(self.pending_poll)
            self.pending_poll = None
        capture_error = self.stop_capture()
        if self.connection is not None:
            try:
                self.connection.close()
            except OSError as error:
                message = f"{message}. Port close failed. {error}"
            self.connection = None
        if capture_error:
            message = f"{message}. Recording failed. {capture_error}"
        self.status.set(message)
        self.connect.configure(text="Connect")
        self.record.configure(state="disabled")
        for widget in (self.port, self.baud, self.refresh):
            widget.configure(state="normal")
        self.parity.configure(state="readonly")

    def destroy(self):
        if self.connection is not None:
            self.disconnect()
        super().destroy()
