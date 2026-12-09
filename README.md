# HP330 Spectrometer

Reverse-engineering and Windows integration project for the HP330 / HPCS-330 handheld spectrometer.

The goal is to communicate directly with the instrument over USB, automate measurements, log results, and provide a Windows desktop GUI without depending on the vendor application.

## Live USB readback viewer

On Windows, install Python 3.10 or newer with Tcl/Tk support and run these
commands from this repository.

```powershell
py -m pip install -r requirements.txt
py -m hp330
```

Put the HP330 in **Serial Communication** mode, connect it by USB, and close
the vendor application so it releases the COM port. In **Live USB**, select
the COM port and serial settings, then choose **Connect**. The port list puts
USB devices matching the observed HP330 hardware ID first. The default
9600 baud and no parity are starting settings. The repo documents two candidate
baud rates, and the correct model-specific settings still need verification.

The **Live USB** tab displays incoming bytes in hex and ASCII as they arrive.
**Record bytes…** saves incoming data to a binary file starting when recording
begins. The connection sends no serial commands. A meter that waits for a
host request may stay silent until its command sequence is verified and
implemented. Live CCT, CRI, illuminance, and spectrum decoding are pending
a verified measurement response. See [protocol notes](docs/protocol-notes.md)
and the capture workflow under [Hardware testing](#hardware-testing).

### CIE 1931 chromaticity

Open **CIE Chromaticity** for the 2° standard-observer diagram. The chart
uses equal x/y scale, wavelength labels in nm, and a crosshair with numeric
coordinates. **Simulate readings** exercises the moving marker without a
meter. The chart accepts decoded x,y pairs from a single measurement.
A physical meter cannot drive the marker until its response is decoded.

The spectral locus uses 5 nm samples from the
[CIE 1931 2° color-matching functions](https://cie.co.at/datatable/cie-1931-colour-matching-functions-2-degree-observer)
as tabulated in [Colour](https://github.com/colour-science/colour/blob/develop/colour/colorimetry/datasets/cmfs.py).
Coordinates were computed as x = X/(X+Y+Z) and y = Y/(X+Y+Z). The colored
outline is a display approximation.

[Offline CSV viewer and demo](docs/readback-viewer.md)

## Current status

The vendor installer `OHSP330_Setup1.60.9-241213.exe` has been unpacked and analyzed.

Confirmed so far:

- Vendor application: `HPCS-330X.exe`
- Spectral/calculation library: `OHSPEng.dll`
- USB communication is exposed to Windows as a virtual COM / serial interface
- Microsoft `usbser.sys` is used
- Observed USB hardware ID: `USB\VID_0483&PID_5740`
- The vendor application directly uses the Windows serial APIs
- 9600-baud and 2400-baud serial initialization paths exist in the application; their exact model assignment is still being verified
- The software supports multiple HPCS-330 variants
- Full 1 nm spectral data is represented internally as `Spect1nmData`
- HP330 CSV exports contain 401 spectral samples covering 380–780 nm plus calculated photometric/colorimetric results

The exact HPCS-330 request/response command protocol is still being reverse-engineered. Packet observations from unrelated supported instruments are intentionally not treated as HP330 commands until verified.

See [docs/protocol-notes.md](docs/protocol-notes.md) for the working protocol map.

## Intended functionality

The planned Windows application will eventually support:

- Automatic HP330 discovery
- USB/COM connection
- Triggering measurements
- CCT
- Illuminance
- CRI / Ra
- R1–R15 including R9
- CIE chromaticity coordinates
- Duv
- SDCM
- Peak/dominant wavelength
- Irradiance
- 380–780 nm spectral graph
- Raw packet logging
- CSV/data logging
- Configurable pass/fail limits
- Production-test workflows

## Hardware testing

For live protocol verification, the preferred capture is:

1. HP330 in **Serial Communication** mode
2. Start a USBPcap/Wireshark capture
3. Launch the official HPCS-330X software
4. Connect to the instrument
5. Perform exactly one measurement
6. Save the corresponding HP330 CSV
7. Disconnect
8. Stop the capture

A matching `.pcapng` + CSV allows the raw USB/serial traffic to be correlated with known measurement and spectral values.

## Safety / development rule

Until the protocol is fully understood, development tools should favor read/query operations and preserve raw traffic. Unknown commands should not be sent to physical hardware without understanding their purpose, because the vendor software may also contain calibration, configuration, or firmware-update commands.
