import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("astropy_healpix")
pytest.importorskip("PIL")
from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy_healpix import HEALPix
from PIL import Image

spec = importlib.util.spec_from_file_location("bst", Path(__file__).resolve().parents[2] / "tools" / "build_sky_textures.py")
bst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bst)


def logn(l_deg, b_deg):
    l, b = np.radians(l_deg), np.radians(b_deg)
    return 20.0 + 0.5 * np.cos(l) * np.cos(b) + 0.5 * np.sin(b)      # smooth at the poles


def write_healpix(path, coordsys="G", nside=64, extra_col=False):
    hp = HEALPix(nside=nside, order="ring")
    lon, lat = hp.healpix_to_lonlat(np.arange(hp.npix))
    if coordsys == "G":
        l, b = lon.to_value(u.deg), lat.to_value(u.deg)
    else:
        g = SkyCoord(ra=lon, dec=lat, frame="icrs").galactic
        l, b = g.l.deg, g.b.deg
    cols = [fits.Column(name="NHI", format="E", array=(10 ** logn(l, b)).astype(np.float32))]
    if extra_col:
        cols.append(fits.Column(name="OTHER", format="E", array=np.zeros(hp.npix, np.float32)))
    hdu = fits.BinTableHDU.from_columns(cols)
    hdu.header.update(NSIDE=nside, ORDERING="RING", COORDSYS=coordsys)
    fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(path)


@pytest.mark.parametrize("coordsys", ["G", "C"])
def test_healpix_orientation(tmp_path, coordsys):
    p = tmp_path / "m.fits"
    write_healpix(p, coordsys)
    vals, nside, order, cs, col = bst.read_healpix(p, None)
    W = 512
    img = np.log10(bst.healpix_to_plate_carree(vals, nside, order, cs, W))
    L, B = bst.grid(W)
    err = np.abs(img - logn(L, B))
    assert np.median(err) < 0.01 and np.percentile(err, 99) < 0.05          # whole map matches the analytic field
    # l = 0 at the centre column, l = +90 a quarter of the way in from the LEFT, top row is b = +90
    assert img[W // 4, W // 2] == pytest.approx(logn(0, 0), abs=0.02)
    assert img[W // 4, W // 4] == pytest.approx(logn(90, 0), abs=0.02)         # cos(90 deg) = 0: lower than the centre
    assert img[W // 4, W // 2] > img[W // 4, W // 4]
    assert img[2, W // 2] > img[-3, W // 2]                                      # sin(b): top brighter than bottom


def test_header_must_be_complete(tmp_path):
    p = tmp_path / "m.fits"
    write_healpix(p, extra_col=True)
    with pytest.raises(SystemExit, match="choose one"):
        bst.read_healpix(p, None)
    assert bst.read_healpix(p, "NHI")[4] == "NHI"
    hdu = fits.open(p)
    del hdu[1].header["COORDSYS"]
    hdu.writeto(tmp_path / "bad.fits")
    with pytest.raises(SystemExit, match="COORDSYS"):
        bst.read_healpix(tmp_path / "bad.fits", "NHI")


def test_stretch_and_colormap():
    t, lo, hi = bst.stretch(np.array([1e19, 1e20, 1e21, 0.0, np.nan]), 19.0, 21.0)
    assert (lo, hi) == (19.0, 21.0) and np.allclose(t, [0, 0.5, 1, 0, 0])
    rgb = bst.apply_colormap(np.array([0.0, 1.0]))
    assert tuple(rgb[0]) == (0, 0, 4) and tuple(rgb[1]) == (252, 255, 190)


def ramp_image(w=1024):
    """Source image whose red channel encodes the column and green the row."""
    h = w // 2
    x, y = np.meshgrid(np.arange(w) * 255 // (w - 1), np.arange(h) * 255 // (h - 1))
    return np.stack([x, y, np.zeros_like(x)], axis=-1).astype(np.uint8)


def test_optical_identity_and_mirror():
    src = ramp_image()
    same = bst.resample_optical(src, 1024, "galactic", 0.0, "left")
    assert np.abs(same.astype(int) - src.astype(int)).max() <= 2
    mirrored = bst.resample_optical(src, 1024, "galactic", 0.0, "right")
    assert np.abs(mirrored[:, :, 0].astype(int) - src[:, ::-1, 0].astype(int)).max() <= 3
    shifted = bst.resample_optical(src, 1024, "galactic", 90.0, "left")         # source centre is l = 90 (increasing left)
    assert abs(int(shifted[256, 256, 0]) - 127) <= 2                             # output l = 90 is a quarter in from the left: the source centre
    assert abs(int(shifted[256, 512, 0]) - 191) <= 2                             # output l = 0 is 90 deg to the right of the source centre


def test_optical_equatorial_places_galactic_centre():
    src = ramp_image(2048)                                           # RA increases to the left, centre RA = 180
    out = bst.resample_optical(src, 1024, "equatorial", 180.0, "left")
    gc = SkyCoord(l=0 * u.deg, b=0 * u.deg, frame="galactic").icrs
    d = ((gc.ra.deg - 180.0 + 180.0) % 360.0) - 180.0
    expected_col = (0.5 - d / 360.0) * 255                           # red channel encodes the source column
    expected_row = (0.5 - gc.dec.deg / 180.0) * 255
    px = out[256, 512]                                               # output centre is (l, b) = (0, 0)
    assert abs(int(px[0]) - expected_col) < 3 and abs(int(px[1]) - expected_row) < 3


def test_cli_requires_explicit_conventions(tmp_path, capsys):
    img = tmp_path / "o.png"
    Image.fromarray(ramp_image(256)).save(img)
    with pytest.raises(SystemExit):
        bst.main(["--out", str(tmp_path / "o"), "--optical", str(img), "--optical-credit", "x"])         # frame/centre/direction missing
    with pytest.raises(SystemExit):
        bst.main(["--out", str(tmp_path / "o"), "--hi4pi", "x.fits"])                                     # credit missing


def test_cli_end_to_end(tmp_path):
    fitsfile, img = tmp_path / "m.fits", tmp_path / "o.png"
    write_healpix(fitsfile)
    Image.fromarray(ramp_image(512)).save(img)
    out = tmp_path / "sky"
    assert bst.main(["--out", str(out), "--width", "256", "--hi4pi", str(fitsfile), "--hi-credit", "test hi", "--optical", str(img),
                     "--optical-frame", "galactic", "--optical-centre-l", "0", "--optical-increases", "left", "--optical-credit", "test mw"]) == 0
    m = json.loads((out / "manifest.json").read_text())
    assert [l["id"] for l in m["layers"]] == ["hi", "optical"] and m["layers"][0]["credit"] == "test hi"
    assert Image.open(out / "hi4pi.png").size == (256, 128) and Image.open(out / "milkyway.jpg").size == (256, 128)


def test_non_2to1_image_is_refused(tmp_path):
    img = tmp_path / "aitoff.png"
    Image.fromarray(np.zeros((100, 150, 3), np.uint8)).save(img)
    with pytest.raises(SystemExit, match="not 2:1"):
        bst.main(["--out", str(tmp_path / "o"), "--optical", str(img), "--optical-frame", "galactic", "--optical-centre-l", "0",
                  "--optical-increases", "left", "--optical-credit", "x"])


def test_sixteen_bit_tiff_is_scaled(tmp_path):
    tifffile = pytest.importorskip("tifffile")
    a = np.zeros((64, 128, 3), np.uint16)
    a[..., 0] = 65535
    tifffile.imwrite(tmp_path / "s.tif", a)
    out = tmp_path / "sky"
    assert bst.main(["--out", str(out), "--width", "64", "--optical", str(tmp_path / "s.tif"), "--optical-frame", "galactic",
                     "--optical-centre-l", "0", "--optical-increases", "left", "--optical-credit", "x"]) == 0
    px = np.asarray(Image.open(out / "milkyway.jpg"))
    assert px[..., 0].mean() > 240 and px[..., 1].mean() < 15
