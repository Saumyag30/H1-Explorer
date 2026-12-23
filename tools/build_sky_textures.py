#!/usr/bin/env python
"""Build the sky background textures for H1 Explorer from files YOU have downloaded (spec 11 section 4).

Nothing is downloaded and no file name, column or licence is assumed: every input is a path you give, every
convention of the input image is a required argument, and the credit line shown in the app is a required argument too.
Run once, then commit the output only after checking each source's redistribution terms (THIRD_PARTY.md).

Output convention (also written to manifest.json and read by the front end):
  plate carree, Galactic, l = 0 at the image centre, l increasing to the LEFT, top row b = +90, bottom row b = -90.

Example
  python tools/build_sky_textures.py \\
      --hi4pi D:/downloads/NHI_HPX.fits --hi-column NHI \\
      --hi-credit "HI4PI Collaboration 2016, A&A 594, A116" \\
      --optical D:/downloads/gaia_sky.png --optical-frame galactic --optical-centre-l 0 --optical-increases left \\
      --optical-credit "ESA/Gaia/DPAC" --width 4096

Requires: pip install "h1explorer[tools]"  (astropy-healpix, pillow)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

CONVENTION = "plate carree, Galactic, l = 0 at the image centre, l increases to the left, top row b = +90, bottom row b = -90"
# Colour map for the H I image: black -> indigo -> magenta -> orange -> pale yellow (own definition, no external map)
CMAP_STOPS = [(0.0, (0, 0, 4)), (0.25, (60, 15, 110)), (0.5, (180, 55, 90)), (0.75, (245, 140, 30)), (1.0, (252, 255, 190))]


def grid(width: int) -> tuple[np.ndarray, np.ndarray]:
    """Galactic (l, b) in degrees of every output pixel centre; shapes (H, W). l in [0, 360)."""
    height = width // 2
    x = (np.arange(width) + 0.5) / width
    y = (np.arange(height) + 0.5) / height
    l = (180.0 - 360.0 * x) % 360.0                 # u = 0 -> l = +180 (left edge), u = 0.5 -> 0, u = 1 -> -180
    b = 90.0 - 180.0 * y
    return np.meshgrid(l, b)


def healpix_to_plate_carree(values: np.ndarray, nside: int, ordering: str, coordsys: str, width: int) -> np.ndarray:
    """Bilinear sample of a HEALPix map on the output grid. coordsys 'G' (Galactic) or 'C' (equatorial, converted)."""
    import astropy.units as u
    from astropy_healpix import HEALPix
    from astropy.coordinates import Galactic, SkyCoord

    hp = HEALPix(nside=nside, order=ordering.lower(), frame=Galactic())
    L, B = grid(width)
    if coordsys == "G":
        lon, lat = L * u.deg, B * u.deg
    elif coordsys == "C":
        c = SkyCoord(l=L.ravel() * u.deg, b=B.ravel() * u.deg, frame="galactic").icrs
        lon, lat = c.ra.reshape(L.shape), c.dec.reshape(L.shape)
        hp = HEALPix(nside=nside, order=ordering.lower())
    else:
        raise ValueError(f"COORDSYS {coordsys!r} not understood: expected 'G' or 'C'")
    return np.asarray(hp.interpolate_bilinear_lonlat(lon, lat, values), dtype=np.float64)


def read_healpix(path: Path, column: str | None) -> tuple[np.ndarray, int, str, str, str]:
    """(values, nside, ordering, coordsys, column used). Standard HEALPix FITS keywords NSIDE, ORDERING, COORDSYS must be present."""
    from astropy.io import fits

    with fits.open(path, memmap=True) as hdul:
        hdu = next((h for h in hdul if h.data is not None and getattr(h, "columns", None) is not None), None)
        if hdu is None:
            raise SystemExit(f"{path}: no binary table found; only HEALPix tables are supported (spec 11 section 4)")
        names = list(hdu.columns.names)
        if column is None:
            if len(names) != 1:
                raise SystemExit(f"{path}: columns are {names}; choose one with --hi-column")
            column = names[0]
        if column not in names:
            raise SystemExit(f"{path}: no column {column!r}; columns are {names}")
        h = hdu.header
        for k in ("NSIDE", "ORDERING", "COORDSYS"):
            if k not in h:
                raise SystemExit(f"{path}: header keyword {k} is missing; refusing to guess it")
        vals = np.asarray(hdu.data[column], dtype=np.float64).ravel()
        coordsys = str(h["COORDSYS"]).strip().upper()[:1]
        return vals, int(h["NSIDE"]), str(h["ORDERING"]).strip(), coordsys, column


def stretch(nhi: np.ndarray, vmin: float | None, vmax: float | None) -> tuple[np.ndarray, float, float]:
    """log10 stretch to [0, 1]. Default limits: 1st percentile and 99.9th percentile of the positive finite values."""
    with np.errstate(divide="ignore", invalid="ignore"):
        lg = np.where(nhi > 0, np.log10(nhi), np.nan)
    good = lg[np.isfinite(lg)]
    if good.size == 0:
        raise SystemExit("the H I map has no positive finite values")
    lo = float(np.percentile(good, 1.0)) if vmin is None else vmin
    hi = float(np.percentile(good, 99.9)) if vmax is None else vmax
    t = np.clip((lg - lo) / (hi - lo), 0.0, 1.0)
    return np.where(np.isfinite(t), t, 0.0), lo, hi


def apply_colormap(t: np.ndarray) -> np.ndarray:
    xs = [s[0] for s in CMAP_STOPS]
    out = np.stack([np.interp(t, xs, [s[1][k] for s in CMAP_STOPS]) for k in range(3)], axis=-1)
    return np.round(out).astype(np.uint8)


def resample_optical(img: np.ndarray, width: int, frame: str, centre_deg: float, increases: str) -> np.ndarray:
    """Resample a full-sky plate-carree image (uint8, H x W x 3) onto the output convention.
    frame: 'galactic' or 'equatorial' (RA, Dec); centre_deg: longitude at the image centre; increases: 'left' or 'right'."""
    from scipy.ndimage import map_coordinates

    L, B = grid(width)
    if frame == "equatorial":
        import astropy.units as u
        from astropy.coordinates import SkyCoord
        c = SkyCoord(l=L.ravel() * u.deg, b=B.ravel() * u.deg, frame="galactic").icrs
        lon, lat = c.ra.deg.reshape(L.shape), c.dec.deg.reshape(L.shape)
    elif frame == "galactic":
        lon, lat = L, B
    else:
        raise ValueError(frame)
    sh, sw = img.shape[:2]
    d = ((lon - centre_deg + 180.0) % 360.0) - 180.0               # signed offset from the centre longitude, (-180, 180]
    u_ = 0.5 - d / 360.0 if increases == "left" else 0.5 + d / 360.0
    xs, ys = u_ * sw - 0.5, (0.5 - lat / 180.0) * sh - 0.5
    ys = np.clip(ys, 0, sh - 1)
    out = np.stack([map_coordinates(img[..., k].astype(np.float32), [ys, xs], order=1, mode="grid-wrap") for k in range(3)], axis=-1)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "frontend" / "public" / "sky"), help="output folder (default: frontend/public/sky, copied into the app on build)")
    ap.add_argument("--width", type=int, default=4096, help="texture width in pixels; height is half (8192 for high-end GPUs, 4096 default)")
    ap.add_argument("--hi4pi", help="HI4PI N_HI HEALPix FITS table you downloaded")
    ap.add_argument("--hi-column", help="column holding N_HI (required if the table has several)")
    ap.add_argument("--hi-credit", help="credit line shown in the app for this layer (required with --hi4pi)")
    ap.add_argument("--hi-vmin", type=float, help="log10 N_H lower limit (default 1st percentile)")
    ap.add_argument("--hi-vmax", type=float, help="log10 N_H upper limit (default 99.9th percentile)")
    ap.add_argument("--optical", help="full-sky plate-carree image you downloaded (PNG or JPEG)")
    ap.add_argument("--optical-frame", choices=["galactic", "equatorial"], help="coordinate frame of that image (required)")
    ap.add_argument("--optical-centre-l", type=float, help="longitude (l, or RA if equatorial) at the image centre, degrees (required)")
    ap.add_argument("--optical-increases", choices=["left", "right"], help="direction in which that longitude increases across the image (required)")
    ap.add_argument("--optical-credit", help="credit line shown in the app (required with --optical)")
    a = ap.parse_args(argv)
    if not (a.hi4pi or a.optical):
        ap.error("give --hi4pi and/or --optical")
    if a.hi4pi and not a.hi_credit:
        ap.error("--hi-credit is required with --hi4pi (the app shows it; check the source's terms)")
    if a.optical and not (a.optical_frame and a.optical_centre_l is not None and a.optical_increases and a.optical_credit):
        ap.error("--optical needs --optical-frame, --optical-centre-l, --optical-increases and --optical-credit; none of them is guessed")
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    layers = []
    if a.hi4pi:
        vals, nside, ordering, coordsys, col = read_healpix(Path(a.hi4pi), a.hi_column)
        print(f"H I: column {col}, NSIDE {nside}, ordering {ordering}, COORDSYS {coordsys}")
        t, lo, hi = stretch(healpix_to_plate_carree(vals, nside, ordering, coordsys, a.width), a.hi_vmin, a.hi_vmax)
        Image.fromarray(apply_colormap(t)).save(out / "hi4pi.png")
        layers.append(dict(id="hi", label="H I column density (HI4PI)", file="hi4pi.png", width=a.width, height=a.width // 2, credit=a.hi_credit,
                           stretch=dict(kind="log10", min=lo, max=hi, unit="cm^-2", colormap="own: black, indigo, magenta, orange, pale yellow")))
        print(f"  log10(N_H / cm^-2) stretched from {lo:.2f} to {hi:.2f}")
    if a.optical:
        src = Image.open(a.optical)
        print(f"optical: {src.size[0]} x {src.size[1]} pixels, mode {src.mode}")
        if abs(src.size[0] / src.size[1] - 2.0) > 0.01:
            raise SystemExit(f"{a.optical}: {src.size[0]} x {src.size[1]} is not 2:1. A full-sky plate carree (equirectangular) image is exactly twice as wide as tall; "
                             "other projections (Aitoff, Hammer, Mollweide) cannot be used by this script.")
        img = np.asarray(src.convert("RGB"))        # 16-bit TIFFs are scaled to 8 bit by Pillow
        res = resample_optical(img, a.width, a.optical_frame, a.optical_centre_l, a.optical_increases)
        Image.fromarray(res).save(out / "milkyway.jpg", quality=85)
        layers.append(dict(id="optical", label="Optical Milky Way", file="milkyway.jpg", width=a.width, height=a.width // 2, credit=a.optical_credit,
                           source_frame=a.optical_frame, source_centre_deg=a.optical_centre_l, source_increases=a.optical_increases))
    (out / "manifest.json").write_text(json.dumps(dict(version=1, convention=CONVENTION, layers=layers), indent=2))
    print(f"wrote {len(layers)} layer(s) to {out}")
    print("Before committing or redistributing these files, check each source's licence and add it to THIRD_PARTY.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
