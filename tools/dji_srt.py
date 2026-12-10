"""DJI flight subtitles (.SRT, "Video Subtitles" on in DJI Fly): position and height for every video frame.

Shared by tools/video_eval.py and tools/sim_vs_real.py; standard library only, so it also runs in the simulator's
Python. The SRT has no heading and no gimbal angle.
"""
import bisect
import math
import re

M_PER_DEG = 111132.0


def read_srt(path):
    """DJI subtitles: per block (start time s, latitude, longitude, height above take-off m), sorted by time."""
    stamp = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->")
    field = re.compile(r"([A-Za-z_]+)\s*:\s*(-?\d+(?:\.\d+)?)")
    rows = []
    for block in re.split(r"\n\s*\n", open(path, encoding="utf-8", errors="replace").read()):
        m = stamp.search(block)
        if not m:
            continue
        t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 10 ** len(m[4])
        f = {k.lower(): float(v) for k, v in field.findall(block[m.end():])}
        lat, lon = f.get("latitude"), f.get("longitude", f.get("longtitude"))   # some DJI firmware spells it so
        if lat is None or lon is None or (abs(lat) < 1e-6 and abs(lon) < 1e-6):   # 0,0: no fix yet
            lat = lon = None
        rows.append((t, lat, lon, f.get("rel_alt", f.get("altitude"))))
    return sorted(rows)


class Track:
    """Position at a video time from the SRT, with the course over ground across +-1 s."""

    def __init__(self, rows):
        self.rows = [r for r in rows if r[1] is not None]
        self.t = [r[0] for r in self.rows]
        lat0 = self.rows[0][1] if self.rows else 0.0
        self.kx = M_PER_DEG * math.cos(math.radians(lat0))

    def _at(self, t):
        i = bisect.bisect_left(self.t, t)
        if i == len(self.t) or (i > 0 and t - self.t[i - 1] < self.t[i] - t):
            i -= 1
        return self.rows[i]

    def at(self, t):
        """(lat, lon, alt_m, course_deg or None, speed m/s or None), or None without a fix near t."""
        if not self.rows:
            return None
        r = self._at(t)
        if abs(r[0] - t) > 1.0:
            return None
        a, b = self._at(t - 1.0), self._at(t + 1.0)
        de, dn = (b[2] - a[2]) * self.kx, (b[1] - a[1]) * M_PER_DEG
        d, dt = math.hypot(de, dn), b[0] - a[0]
        course = math.degrees(math.atan2(de, dn)) % 360 if d >= 1.0 else None
        return r[1], r[2], r[3], course, (d / dt if dt > 0 else None)
