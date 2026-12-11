"""level c: the bump field as a hillshade, its spacing down the fall line, its uphill drift and its bytes"""
import io, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
d = sys.argv[1]; keys = sys.argv[2].split(",")
Z = np.load(os.path.join(d, "levelc.npz")); res = 0.5
st, fx, fy = Z["strength"], Z["fx"], Z["fy"]
fld = st > 0.3
mfx, mfy = float(fx[fld].mean()), float(fy[fld].mean()); l = math.hypot(mfx, mfy); mfx, mfy = mfx / l, mfy / l
out = {}
tiles = []
for k in keys:
    b = Z["b" + k].astype(np.float64)
    gr, gc = np.gradient(b * 6, res)   # exaggerated x6 so cm show
    nz = 1 / np.sqrt(1 + gr ** 2 + gc ** 2)
    sh = np.clip(nz * (0.64 + 0.77 * (gc * -0.707 + gr * 0.707)), 0, 1)
    im = Image.fromarray((np.where(fld, 1.0, 0.75) * sh * 255).astype(np.uint8)).convert("RGB")
    ImageDraw.Draw(im).text((6, 6), f"{k} passes", fill=(200, 0, 0)); tiles.append(im)
    # spacing down the fall line: the power spectrum of b over the strong field, along the mean fall direction
    bb = np.where(fld, b - b[fld].mean(), 0.0)
    Fh = np.abs(np.fft.rfft2(bb)) ** 2
    ky = np.fft.fftfreq(bb.shape[0], res)[:, None]; kx = np.fft.rfftfreq(bb.shape[1], res)[None, :]
    kn = np.hypot(kx, ky); kU = np.abs(kx * mfx - ky * mfy)
    band = (kn > 1 / 12) & (kn < 1 / 2.5)
    kpk = kn[band][np.argmax(Fh[band])]
    ang = math.degrees(math.acos(min(1, kU[band][np.argmax(Fh[band])] / kpk)))
    # bytes: the field as an 8-bit PNG (1 cm steps, offset 1.28 m) over its own bounding box
    rr, cc = np.nonzero(st > 0.05)
    crop = b[rr.min():rr.max() + 1, cc.min():cc.max() + 1]
    q = np.clip(np.rint(crop * 100 + 128), 0, 255).astype(np.uint8)
    buf = io.BytesIO(); Image.fromarray(q).save(buf, "PNG", optimize=True)
    area_ha = (st > 0.05).sum() * res * res / 1e4
    out[k] = dict(peak_wavelength_m=round(1 / kpk, 2), peak_angle_from_fall_deg=round(ang), png_bytes=buf.tell(),
                  field_ha=round(area_ha, 2), bytes_per_ha=int(buf.tell() / area_ha))
# uphill drift between the last two snapshots: shift of b along the fall line that best matches (cross-correlation)
if len(keys) >= 2:
    a, b = (Z["b" + k].astype(np.float64) for k in keys[-2:])
    best = None
    for s in np.arange(-6, 6.01, 0.25):
        from scipy import ndimage
        sh = ndimage.shift(a, (s * mfy / res, -s * mfx / res), order=1, mode="nearest")   # +s moves a downhill
        c = np.corrcoef(sh[fld], b[fld])[0, 1]
        if best is None or c > best[1]:
            best = (s, c)
    out["drift_m_downhill"] = dict(between=keys[-2:], shift=best[0], corr=round(best[1], 3))
W = sum(t.width for t in tiles) + 6 * (len(tiles) - 1)
img = Image.new("RGB", (W, tiles[0].height), (255, 255, 255)); x = 0
for t in tiles: img.paste(t, (x, 0)); x += t.width + 6
img.save(os.path.join(d, "feat-684-levelc.png"), optimize=True)
json.dump(out, open(os.path.join(d, "levelc_view.json"), "w"), indent=1); print(json.dumps(out, indent=1))
