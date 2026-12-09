"""Read measurements from HP330 text exports."""
import csv
import io
import math
import re
from dataclasses import dataclass
from pathlib import Path


FIELD_NAMES = {
    0: "Illuminance", 1: "Irradiance", 19: "x", 20: "y", 21: "u", 22: "v",
    23: "u'", 24: "v'", 28: "Peak wavelength", 29: "Central wavelength",
    30: "Dominant wavelength", 31: "Centroid wavelength", 32: "Half width",
    34: "CRI Ra", 35: "Ravg", 57: "CCT", 58: "Purity", 59: "SDCM",
    60: "Duv", 61: "S/P", 78: "Dark signal", 79: "Peak signal",
    80: "Integration time", **{35 + n: f"R{n}" for n in range(1, 16)},
}


@dataclass(frozen=True)
class Readback:
    spectrum: dict[int, float]
    records: list[tuple[str, ...]]
    source: str


def decode_export(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16").rstrip("\0")
    data = data.rstrip(b"\0")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def number(value: str) -> float | None:
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed if math.isfinite(parsed) else None


def wavelength(cell: str) -> int | None:
    match = re.fullmatch(r"(\d{3})(?:\s*nm)?", cell, re.IGNORECASE)
    if match and 380 <= int(match[1]) <= 780:
        return int(match[1])
    return None


def parse_readback(source: str) -> Readback:
    lines = [line for line in source.splitlines() if line.strip()]
    if not lines:
        raise ValueError("The export is empty.")
    # Some vendor exports mix short metadata records and long spectrum rows.
    # Count separated records instead of requiring a uniform column count.
    delimiter = max(
        (",", ";", "\t"),
        key=lambda sep: sum(sep in line for line in lines),
    )
    rows = [
        tuple(cell.strip() for cell in row)
        for row in csv.reader(io.StringIO(source), delimiter=delimiter, strict=True)
        if any(cell.strip() for cell in row)
    ]
    spectrum = {}
    records = []
    index = 0
    while index < len(rows):
        row = rows[index]
        fields = tuple(cell.replace(",", ".") for cell in row) if delimiter != "," else row
        if len(row) > 2 and index + 1 < len(rows):
            # A spectrum may be stored across adjacent wavelength and value rows.
            # An optional label in the first column is permitted on either row.
            wavelengths = tuple(map(wavelength, row))
            axis = wavelengths[1:] if wavelengths[0] is None else wavelengths
            if len(axis) >= 3 and all(w is not None for w in axis) and all(
                right == left + 1 for left, right in zip(axis, axis[1:])
            ):
                values = rows[index + 1]
                if len(values) == len(axis) + 1 and number(values[0]) is None:
                    values = values[1:]
                samples = [
                    number(cell.replace(",", ".") if delimiter != "," else cell)
                    for cell in values
                ]
                if len(axis) == len(samples) and any(v is not None for v in samples):
                    spectrum.update((w, v) for w, v in zip(axis, samples) if v is not None)
                    index += 2
                    continue
        if len(row) == 2 and (nm := wavelength(row[0])) is not None:
            sample = number(fields[1])
            if sample is not None:
                spectrum[nm] = sample
                index += 1
                continue
        if len(row) >= 2 and row[0].isascii() and row[0].isdigit() and len(row[0]) <= 2:
            label = FIELD_NAMES.get(int(row[0]))
            if label:
                row = (label, *row[1:], f"ID {row[0]}")
        records.append(row)
        index += 1
    return Readback(dict(sorted(spectrum.items())), records, source)


def load_readback(path: Path) -> Readback:
    return parse_readback(decode_export(path.read_bytes()))


def export_spectrum(path: Path, spectrum: dict[int, float]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("wavelength_nm", "value"))
        writer.writerows(sorted(spectrum.items()))


def demo_readback() -> Readback:
    rows = ["Model,Synthetic HP330 example", "57,4025,K", "0,614,lx",
            "34,93.2", "44,81.7", "19,0.381", "20,0.379", "Wavelength (nm),Value"]
    for nm in range(380, 781):
        blue = 0.75 * math.exp(-((nm - 452) / 15) ** 2)
        broad = math.exp(-((nm - 580) / 74) ** 2)
        rows.append(f"{nm},{blue + broad:.5f}")
    return parse_readback("\n".join(rows))
