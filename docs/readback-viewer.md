# Readback formats and verification

Open an export with **Open CSV…**. The Spectrum tab plots values in their
exported scale and shows the nearest available sample as you move across it.
Gaps in the line mark missing wavelengths. **Export spectrum…** writes
recognized samples as `wavelength_nm,value`.

The importer accepts comma, semicolon, or tab separation and recognizes
two-column wavelength/value records and adjacent wavelength and value rows.
It accepts UTF-8, BOM-marked UTF-16, and Windows-1252 text, including trailing
NUL padding. Numeric field IDs at the start of a record display the labels
from the [observed field map](csv-format.md) where available. The Source CSV
tab keeps the original decoded records available for inspection.

## Validating an export from your meter

1. Export one reading in the vendor application and open the CSV in the viewer.
2. For a standard 380–780 nm export, confirm that the viewer finds 401 samples.
3. Compare CCT, illuminance, and CRI Ra against the vendor display for that reading.
4. Export the spectrum and spot-check values at 380 nm, around the peak, and at
   780 nm. The viewer preserves the exported scale.

The demo generates synthetic data. A vendor export from each model or software
version under test can help confirm the layout and field mapping. For future
live USB support, collect a matching packet capture and CSV using the
[hardware testing workflow](../README.md#hardware-testing). Record the meter
model, firmware, and vendor software version with the pair.
