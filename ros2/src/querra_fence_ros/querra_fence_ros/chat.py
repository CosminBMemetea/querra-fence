"""Plain answers about what the drone sees and does, built only from live ROS 2 facts (no language model).

robot_chat.py feeds a Facts object from the topics; answer() turns a typed or spoken question into a short answer.
Every number comes from a topic: the newest detections, the confirmed alerts (with their refined positions), the
vehicle's position, the re-fly status and report, the detector's latency. A question it does not understand gets
the list of things it can answer, never a guess. Standard library only, so the tests run without ROS.
"""
import math
import re
import statistics
import time
from collections import Counter

FAULTS = ("wire_break", "fallen_post", "branch")
NAMES = {"post": ("post", "posts"), "wire": ("wire", "wires"), "cow": ("cow", "cows"), "sheep": ("sheep", "sheep"),
         "wire_break": ("broken wire", "broken wires"), "fallen_post": ("fallen post", "fallen posts"),
         "branch": ("branch on the wires", "branches on the wires")}
PHASES = {"preflight": "getting ready on the pad", "on_pad": "on the pad", "takeoff": "taking off",
          "transit": "flying to the fence", "inspection": "flying the inspection along the fence",
          "loiter": "holding position", "return": "flying home", "land": "landing", "landing": "landing",
          "offboard": "re-flying a confirmed fault for a close look", "disarmed": "on the ground with the motors off",
          "position": "under the pilot's control", "altitude": "under the pilot's control",
          "manual": "under the pilot's control"}
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
M_LAT = 111132.0           # metres per degree of latitude
STALE_S = 3.0              # older facts count as missing
CAPABILITIES = ("what I see right now, which faults I've confirmed and where they are, where I am and what I'm "
                "doing, how the close-up checks went, and how fast the detector runs")


def plural(n, cls):
    one, many = NAMES.get(cls, (cls, cls + "s"))
    return f"{n} {one if n == 1 else many}"


def article(cls):
    return "a " + NAMES.get(cls, (cls,))[0]


def join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def offset_m(lat1, lon1, lat2, lon2):
    """Distance (m) and bearing (degrees from north, clockwise) from point 1 to point 2; flat earth, fine within km."""
    dn = (lat2 - lat1) * M_LAT
    de = (lon2 - lon1) * M_LAT * math.cos(math.radians(lat1))
    return math.hypot(dn, de), math.degrees(math.atan2(de, dn)) % 360.0


def compass(deg):
    return COMPASS[int((deg % 360.0 + 22.5) // 45.0) % 8]


def ok(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x))


class Facts:
    """What the robot knows, updated by the ROS 2 callbacks. Times are time.monotonic() seconds."""

    def __init__(self):
        self.tel_by_source = {}      # source -> dict(lat, lon, alt, heading, speed, phase, source, t)
        self.dets, self.t_dets = [], None
        self.frame_times, self.latency = [], []
        self.alerts = {}             # id -> dict(id, cls, lat, lon, conf, frames, sightings)
        self.refly, self.t_refly, self.report = None, None, None

    def on_telemetry(self, lat, lon, alt, heading, speed, phase, source, t=None):
        self.tel_by_source[source or "?"] = dict(lat=lat, lon=lon, alt=alt, heading=heading, speed=speed,
                                                 phase=phase, source=source, t=time.monotonic() if t is None else t)

    def tel(self, now=None):
        """The flight controller's own pose when it is fresh, otherwise the simulator's; None if both are stale."""
        now = time.monotonic() if now is None else now
        fresh = {s: v for s, v in self.tel_by_source.items() if now - v["t"] <= STALE_S}
        return fresh.get("px4") or next(iter(fresh.values()), None)

    def on_detections(self, dets, t=None):
        t = time.monotonic() if t is None else t
        self.dets, self.t_dets = list(dets), t
        self.frame_times = [x for x in self.frame_times if t - x <= 5.0] + [t]

    def on_latency(self, ms):
        self.latency = (self.latency + [float(ms)])[-90:]

    def on_alert(self, aid, cls, lat, lon, conf, frames, sightings):
        a = self.alerts.get(aid)
        if a is None:
            self.alerts[aid] = dict(id=aid, cls=cls, lat=lat, lon=lon, conf=conf, frames=frames, sightings=sightings)
        else:                        # an update: the refined position and the sightings so far
            a.update(lat=lat, lon=lon, conf=max(a["conf"], conf), sightings=max(a["sightings"], sightings))

    def on_refly(self, status, t=None):
        self.refly, self.t_refly = status, time.monotonic() if t is None else t

    def fps(self, now=None):
        now = time.monotonic() if now is None else now
        ts = [x for x in self.frame_times if now - x <= 5.0]
        return (len(ts) - 1) / (ts[-1] - ts[0]) if len(ts) > 2 and ts[-1] > ts[0] else 0.0


# ---------------------------------------------------------------- answers
def _where_from(tel, a):
    """'85 m north-east of me' (or the coordinates when the drone's position is unknown)."""
    if tel and ok(tel["lat"]) and ok(tel["lon"]):
        d, b = offset_m(tel["lat"], tel["lon"], a["lat"], a["lon"])
        return "right below me" if d < 8 else f"{d:.0f} m {compass(b)} of me"
    return f"at {a['lat']:.5f}, {a['lon']:.5f}"


def ans_help(f, now):
    return f"I can tell you {CAPABILITIES}. Everything I say comes from live ROS 2 topics, so I never guess a number."


def ans_see(f, now):
    if f.t_dets is None or now - f.t_dets > STALE_S:
        return "I'm not getting camera frames right now."
    counts = Counter(c for c, _ in f.dets)
    things = [plural(counts[c], c) for c in ("post", "wire", "cow", "sheep") if counts[c]]
    faults = []
    for c in FAULTS:
        confs = [s for k, s in f.dets if k == c]
        if confs:
            best = max(confs)
            faults.append(f"{article(c)} (confidence {best:.2f})" if best >= 0.5 else f"maybe {article(c)} ({best:.2f})")
    tel = f.tel(now)
    lead = ""
    if tel and ok(tel["alt"]) and tel["alt"] > 1.0:
        lead = f"From {tel['alt']:.0f} m" + (f", facing {compass(tel['heading'])}" if ok(tel["heading"]) else "") + ": "
    seen = f"I see {join(things)}" if things else "there's no fence in this frame"
    if faults:
        seen += (", and " if things else ", but I see ") + join(faults)
    s = lead + seen + "."
    s += (" A fault is only confirmed when 5 of the last 8 frames see it at the same spot on the ground."
          if faults else " No fault in view.")
    return s[0].upper() + s[1:]


def ans_found(f, now):
    alerts = sorted(f.alerts.values(), key=lambda a: a["id"])
    if not alerts:
        return ("No confirmed fault yet. I report one only when 5 of the last 8 frames see it at the same spot on "
                "the ground, within 5 m.")
    tel = f.tel(now)
    parts = [f"{article(a['cls'])} {_where_from(tel, a)}" for a in alerts]
    n = len(alerts)
    s = f"I've confirmed {n} {'fault' if n == 1 else 'faults'}: {join(parts)}."
    if f.report and f.report.get("results"):
        res = f.report["results"]
        v = sum(r.get("verdict") == "verified" for r in res)
        s += f" On the re-fly I verified {v} of {len(res)} up close."
    return s + " Ask me where one is for its exact position."


def ans_where_fault(f, now, cls):
    hits = sorted((a for a in f.alerts.values() if a["cls"] == cls), key=lambda a: a["id"])
    if not hits:
        seen = any(c == cls and s >= 0.5 for c, s in f.dets) and f.t_dets is not None and now - f.t_dets <= STALE_S
        return (f"I haven't confirmed {article(cls)}." +
                (" I see one in this frame, but it isn't confirmed yet." if seen else ""))
    tel = f.tel(now)
    out = []
    for a in hits:
        out.append(f"Alert {a['id']}, {article(cls)}, is at {a['lat']:.5f}, {a['lon']:.5f}" +
                   ("" if not tel else f": {_where_from(tel, a)}") +
                   f". Seen {a['sightings']} times, best confidence {a['conf']:.2f}.")
    return " ".join(out)


def ans_where_me(f, now):
    tel = f.tel(now)
    if not tel or not ok(tel["lat"]):
        return "I don't have a position right now."
    s = f"I'm at {tel['lat']:.5f}, {tel['lon']:.5f}"
    if ok(tel["alt"]):
        s += f", {tel['alt']:.0f} m above the ground"
    if ok(tel["heading"]):
        s += f", facing {compass(tel['heading'])}"
    if ok(tel["speed"]) and tel["speed"] > 0.3:
        s += f", at {tel['speed']:.1f} m/s"
    s += "."
    if tel.get("phase") in PHASES:
        s += f" I'm {PHASES[tel['phase']]}."
    src = {"px4": "the flight controller's own position", "sim": "the simulator's position"}.get(tel["source"])
    return s + (f" That's {src}." if src else "")


def _refly_now(f, now):
    r = f.refly
    if not r or f.t_refly is None or now - f.t_refly > 120:
        return None
    st, cls, aid = r.get("state"), r.get("cls"), r.get("id")
    what = f"alert {aid}, {article(cls)}" if cls else "the next alert"
    return {"armed": None, "handover": "I've taken over from the mission to check the confirmed faults up close",
            "transit": f"I'm on my way to {what}, to look at it from 6 m",
            "hover": f"I'm hovering over {what}, counting the frames that see it",
            "returning": "I've checked every fault and I'm flying home",
            "finished": f"I've finished the close-up checks: {r.get('verified')} of {r.get('total')} verified",
            "aborted": f"I stopped the close-up checks: {r.get('reason')}"}.get(st)


def ans_status(f, now):
    tel = f.tel(now)
    parts = []
    rf = _refly_now(f, now)
    if rf:
        parts.append(rf + ".")
    elif tel and tel.get("phase") in PHASES:
        parts.append(f"I'm {PHASES[tel['phase']]}.")
    elif tel:
        parts.append("I'm flying.")
    else:
        parts.append("I don't have a flight state right now.")
    n = len(f.alerts)
    parts.append("No fault confirmed so far." if n == 0 else f"{n} {'fault' if n == 1 else 'faults'} confirmed so far.")
    return " ".join(parts)


def ans_verify(f, now):
    if f.report and f.report.get("results"):
        res = f.report["results"]
        items = []
        for r in res:
            what = article(r.get("class", "?"))
            if r.get("verdict") == "verified":
                items.append(f"{what} verified ({r.get('hits')} of {r.get('frames')} frames)")
            else:
                items.append(f"{what}: {r.get('verdict')}")
        alt = f.report.get("altitude_m")
        return f"On the re-fly I checked {len(res)} from {alt:.0f} m: {join(items)}." if ok(alt) else \
            f"On the re-fly I checked {len(res)}: {join(items)}."
    rf = _refly_now(f, now)
    if rf:
        return rf + "."
    return ("I haven't re-flown anything on this flight. After an inspection with the flight controller linked, I go "
            "back to each confirmed fault, drop to 6 m, look from about 4 m away for 5 seconds, and count the frames "
            "that see it.")


def ans_speed(f, now):
    fps = f.fps(now)
    if fps <= 0:
        return "The detector isn't running right now."
    s = f"The detector runs on this Jetson at {fps:.0f} frames per second"
    if f.latency:
        s += f", about {statistics.median(f.latency):.0f} ms per frame"
    return s + ": YOLO11n on TensorRT, in half precision."


FAULT_WORDS = (("wire_break", r"broken|break|snapped|cut wire"), ("fallen_post", r"fallen|down post|post down|post"),
               ("branch", r"branch|tree|stick"))


def answer(question, facts, now=None):
    """A short answer to a plain-language question, from the facts only."""
    now = time.monotonic() if now is None else now
    q = " " + re.sub(r"[^a-z0-9' ]+", " ", (question or "").lower()) + " "
    has = lambda pat: re.search(pat, q) is not None
    if not q.strip():
        return "Ask me what I see, what I've found, where a fault is, or what I'm doing."
    if has(r"what can you|\bhelp\b|capabilit|\bcommands?\b|what do you know"):
        return ans_help(facts, now)
    if has(r"\bwhere\b"):
        if has(r"\byou\b|\bdrone\b|\bam i\b|\byour\b"):
            return ans_where_me(facts, now)
        for cls, pat in FAULT_WORDS:
            if has(pat):
                return ans_where_fault(facts, now, cls)
        if has(r"fault|alert|problem"):
            return ans_found(facts, now)
        return ans_where_me(facts, now)
    if has(r"verif|re ?fly|close ?up|close look|double ?check|\bchecks?\b"):
        return ans_verify(facts, now)
    if has(r"how fast.*(detect|model|jetson|run)|latency|\bfps\b|frames per|inference|tensorrt|how quick"):
        return ans_speed(facts, now)
    if has(r"altitude|how high|height|position|speed|how fast|heading|direction|coordinates|location"):
        return ans_where_me(facts, now)
    if has(r"found|alert|fault|problem|wrong|damage|issue|fence ok|fence okay|is the fence|anything broken"):
        return ans_found(facts, now)
    for cls, pat in FAULT_WORDS[:1] + FAULT_WORDS[2:]:
        if has(pat):
            return ans_where_fault(facts, now, cls)
    if has(r"\bsee\b|\bview\b|camera|\blook|in front|below you|frame|watching|how many"):
        return ans_see(facts, now)
    if has(r"doing|status|phase|mission|happening|\bnow\b|up to|busy|state"):
        return ans_status(facts, now)
    return f"I didn't catch that. I can tell you {CAPABILITIES}."
