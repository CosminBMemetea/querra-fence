"""Generates the tileable grass textures for the "rich" pasture look (no downloaded assets, no licence questions).

    ~/PX4-Autopilot/Tools/setup/macos/.pixi/envs/default/bin/python tools/make_textures.py

Writes models/pasture_ground/materials/textures/grass_albedo.png and grass_normal.png (1024x1024, seamless).
With --frost it writes frost_albedo.png only: dry winter grass under hoar frost, as in the owner's footage of
2026-12-08 (tools/make_dataset.py --winter; the grass normal map is reused).
The noise is built in the frequency domain, so it tiles by construction. The mean colour is kept close to the
"classic" flat green, so the inspection camera sees roughly the same ground the detector was trained on.
"""
import os
import struct
import sys
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "models", "pasture_ground", "materials", "textures")
N = 1024


def periodic_noise(rng, beta, lo=1.0, hi=None, n=None):
    """Tileable noise with a 1/f^beta spectrum between frequencies lo and hi (cycles per tile), scaled to 0..1, on an
    n x n grid (default N)."""
    N = n or globals()["N"]
    f = np.fft.fftfreq(N) * N
    fx, fy = np.meshgrid(f, f)
    r = np.hypot(fx, fy)
    amp = np.zeros_like(r)
    m = (r >= lo) & ((r <= hi) if hi else True)
    amp[m] = r[m] ** (-beta / 2.0)
    spec = amp * np.exp(2j * np.pi * rng.random((N, N)))
    n = np.real(np.fft.ifft2(spec))
    n -= n.min()
    return n / n.max()


def write_png(path, rgb):
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[i].tobytes() for i in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    rng = np.random.default_rng(7)
    os.makedirs(OUT, exist_ok=True)
    patches = periodic_noise(rng, 3.2, 1, 24)          # large lighter / darker patches of grass
    dry = periodic_noise(rng, 2.6, 2, 60)              # dry, yellowish areas
    blades = periodic_noise(rng, 1.0, 60, None)        # fine blade texture
    soil = periodic_noise(rng, 1.4, 30, None)          # rare bare-soil specks

    # sRGB 0..1. Renders come out at about 0.9x the texture, so a mean near (150, 178, 104) renders close to the
    # classic ground (about 141, 163, 104 in the inspection view; checked with tools/snap_world.sh).
    base = np.array([0.60, 0.71, 0.42])
    darker = np.array([0.50, 0.62, 0.34])
    straw = np.array([0.74, 0.72, 0.46])
    dirt = np.array([0.50, 0.43, 0.30])
    # large patches stay subtle: strong ones repeat visibly across a tiled ground
    t = np.clip((patches - 0.35) * 2.2, 0, 1)[..., None] * 0.22
    col = base * (1 - t) + darker * t
    d = np.clip((dry - 0.62) * 3.0, 0, 1)[..., None] * 0.28
    col = col * (1 - d) + straw * d
    col *= (0.86 + 0.28 * blades)[..., None]
    s = (soil > 0.88)[..., None] * 0.5
    col = col * (1 - s) + dirt * s
    rgb = (np.clip(col, 0, 1) * 255).astype(np.uint8)
    write_png(os.path.join(OUT, "grass_albedo.png"), rgb)

    # normal map from a height field of blades + small clumps (tangent space, +Z up)
    hgt = 0.65 * blades + 0.35 * periodic_noise(rng, 2.0, 20, 200)
    gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 6.0
    gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 6.0
    nz = np.ones_like(gx)
    norm = np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm = np.stack([-gx / norm, -gy / norm, nz / norm], -1)
    nrm = nrm.reshape(N // 2, 2, N // 2, 2, 3).mean((1, 3))           # 512 px is enough for the bumps; ~4x smaller file
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    write_png(os.path.join(OUT, "grass_normal.png"), ((nrm * 0.5 + 0.5) * 255).astype(np.uint8))
    print("textures: mean albedo (sRGB) %s" % np.round(rgb.reshape(-1, 3).mean(0)).astype(int).tolist())


def frost():
    """Dry, pale winter grass with hoar frost, some green showing through, dark dead clumps, bare soil here and there,
    as in the owner's footage of 2026-12-08 (tools/make_dataset.py --winter; the grass normal map is reused).

    2048 px for a 48 m tile (2.3 cm a pixel): at the low flight's grazing angle the GPU averages away detail finer than
    about a metre, so the contrast the camera keeps comes from frost and dry patches of 1-6 m, and those would repeat
    visibly every tile on the usual 14 m one. Set so the overcast --winter light renders it near the real ground: about
    118, 114, 105 sRGB with a spread of about 27 in the lower part of the real frames."""
    n, rng = 2048, np.random.default_rng(11)
    noise = lambda beta, lo, hi=None: periodic_noise(rng, beta, lo, hi, n)   # noqa: E731  (cycles per 48 m)
    broad = noise(3.0, 2, 8)                   # 6-24 m: the field drying out or rimed more in places (weak)
    patches = noise(2.6, 8, 48)                # 1-6 m: frost patches and dry ones, the contrast seen from afar
    green = noise(2.8, 6, 60)                  # greener grass showing through
    tufts = noise(2.2, 30, 400)                # straw tussocks, 12 cm-1.6 m
    clumps = noise(1.8, 120, 500)              # dark dead clumps, 10-40 cm
    rimed = noise(1.4, 240, 1000)              # rimed clumps of 5-20 cm
    blades = noise(1.0, 400, None)             # blades and frost crystals
    soil = noise(1.6, 80, None)
    base = np.array([0.47, 0.43, 0.34])
    straw = np.array([0.63, 0.56, 0.41])
    grass = np.array([0.40, 0.46, 0.34])
    rime = np.array([0.90, 0.91, 0.92])
    dirt = np.array([0.38, 0.33, 0.28])
    col = np.broadcast_to(base, (n, n, 3)).copy()
    g = np.clip((green - 0.55) * 2.5, 0, 1)[..., None] * 0.6
    col = col * (1 - g) + grass * g
    t = np.clip((tufts - 0.55) * 3.0, 0, 1)[..., None] * 0.6
    col = col * (1 - t) + straw * t
    f = (np.clip((patches - 0.45) * 2.6, 0, 1) * 0.9 + np.clip((broad - 0.5) * 2.0, 0, 1) * 0.15
         + (blades > 0.6) * 0.3 + np.clip((rimed - 0.6) * 4.0, 0, 1) * 0.3)
    f = np.clip(f, 0, 0.88)[..., None]
    col = col * (1 - f) + rime * f
    dry = np.clip((0.42 - patches) * 3.0, 0, 1)[..., None] * 0.5           # the dry, darker patches between
    col = col * (1 - dry) + np.array([0.36, 0.32, 0.26]) * dry
    col *= (0.66 + 0.68 * blades)[..., None]
    k = np.clip((clumps - 0.66) * 6.0, 0, 1)[..., None] * 0.6
    col = col * (1 - k) + np.array([0.28, 0.25, 0.20]) * k
    s = (soil > 0.9)[..., None] * 0.6
    col = col * (1 - s) + dirt * s
    rgb = (np.clip(col, 0, 1) * 255).astype(np.uint8)
    write_png(os.path.join(OUT, "frost_albedo.png"), rgb)
    print("frost texture: mean albedo (sRGB) %s, spread %s" % (np.round(rgb.reshape(-1, 3).mean(0)).astype(int).tolist(),
                                                               np.round(rgb.reshape(-1, 3).std(0)).astype(int).tolist()))


if __name__ == "__main__":
    frost() if "--frost" in sys.argv[1:] else main()
