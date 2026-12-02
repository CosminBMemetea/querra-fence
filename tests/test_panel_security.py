"""jetson/panel/panel.py: who may press the panel's buttons, and the PIN when config.json asks for one.

The panel listens on every interface of the Jetson, so a web page open in any browser on the same network could
send it requests. These tests run the real request handler on 127.0.0.1 with the devices (hub.py) stubbed out.
"""
import http.client
import http.server
import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
from unittest import mock

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QUERRA_PANEL_CONFIG"] = os.path.join(tempfile.mkdtemp(), "config.json")   # never the repo's folder
sys.modules.setdefault("hub", mock.MagicMock())                                        # no cameras, GPS or GStreamer
_spec = importlib.util.spec_from_file_location("querra_panel", os.path.join(ROOT, "jetson", "panel", "panel.py"))
panel = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(panel)

PIN = "246810"
ME = os.uname().nodename.lower().split(".")[0]


@pytest.fixture
def srv(monkeypatch, tmp_path):
    pressed = []
    monkeypatch.setattr(panel, "act_vision", lambda on: pressed.append(on) or (200, {"ok": True, "code": "vision_on"}))
    monkeypatch.setattr(panel, "state", lambda: {"require_pin": bool(panel.CFG.get("require_pin"))})
    monkeypatch.setattr(panel, "run_dirs", lambda: [])
    (tmp_path / "querra-test-bag").mkdir()
    (tmp_path / "querra-test-bag" / "meta.yaml").write_text("x: 1\n")
    monkeypatch.setattr(panel, "BAGS", str(tmp_path))
    monkeypatch.setitem(panel.CFG, "require_pin", False)
    monkeypatch.setitem(panel.CFG, "pin", PIN)
    monkeypatch.setitem(panel.CFG, "allowed_hosts", ["fence.example"])
    panel.STATE.update(fails=0, locked_until=0.0)
    panel.SESSIONS.clear()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), panel.H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1], pressed
    s.shutdown()
    s.server_close()


def call(port, method, path, body=None, headers=None, ctype="application/json"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Content-Type": ctype} if body is not None else {}
    h.update(headers or {})
    c.request(method, path, body=json.dumps(body) if isinstance(body, dict) else body, headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    is_json = r.getheader("Content-Type", "").startswith("application/json")
    return r.status, (json.loads(data) if is_json else data), r


def own_page(port, **extra):
    return dict({"Origin": "http://127.0.0.1:%d" % port}, **extra)


# --- the checks on their own ---

@pytest.mark.parametrize("host", ["192.168.1.163:8080", "100.117.87.32", "[::1]:8080", "::1", "localhost:8080",
                                  ME + ":8080", ME + ".local:8080", ME + ".tail1234.ts.net", "FENCE.example.", None, ""])
def test_hosts_a_browser_uses_for_the_panel(host):
    with mock.patch.dict(panel.CFG, {"allowed_hosts": ["fence.example"]}):
        assert panel.host_allowed(host)


@pytest.mark.parametrize("host", ["evil.example:8080", "evil.example", "other.tail1234.ts.net", ME + ".evil.example",
                                  "localhost.evil.example", "1.2.3.4.nip.io"])
def test_other_names_are_refused(host):
    assert not panel.host_allowed(host)


def test_origin_must_be_the_panel_itself():
    assert panel.origin_allowed(None, "192.168.1.163:8080")                        # curl, the launcher
    assert panel.origin_allowed("http://192.168.1.163:8080", "192.168.1.163:8080")
    assert not panel.origin_allowed("http://evil.example", "192.168.1.163:8080")
    assert not panel.origin_allowed("http://192.168.1.163:9999", "192.168.1.163:8080")
    assert not panel.origin_allowed("null", "192.168.1.163:8080")                  # sandboxed iframe, file://
    assert not panel.origin_allowed("http://192.168.1.163:8080", None)


# --- the running handler, PIN off (the default) ---

def test_own_page_and_launcher_can_press_buttons(srv):
    port, pressed = srv
    assert call(port, "POST", "/api/vision", {"on": True}, own_page(port))[0] == 200
    assert call(port, "POST", "/api/vision", {"on": False})[0] == 200              # no Origin: curl, the launcher
    assert pressed == [True, False]


def test_another_web_page_cannot_press_buttons(srv):
    port, pressed = srv
    st, res, _ = call(port, "POST", "/api/vision", {"on": True}, {"Origin": "http://evil.example"})
    assert (st, res["code"]) == (403, "origin")
    st, res, _ = call(port, "POST", "/api/vision", '{"on": true}', ctype="text/plain")   # what a cross-site form can send
    assert (st, res["code"]) == (415, "json_only")
    assert pressed == []


def test_dns_rebinding_is_refused(srv):
    port, pressed = srv
    assert call(port, "GET", "/api/state", headers={"Host": "evil.example:%d" % port})[0] == 403
    st, _, _ = call(port, "POST", "/api/vision", {"on": True},
                    {"Host": "evil.example:%d" % port, "Origin": "http://evil.example:%d" % port})
    assert st == 403 and pressed == []
    assert call(port, "GET", "/api/state", headers={"Host": "fence.example:%d" % port})[0] == 200   # allowed_hosts


# --- PIN on ---

def test_pin_needed_and_missing_pin_does_not_lock(srv, monkeypatch):
    port, pressed = srv
    monkeypatch.setitem(panel.CFG, "require_pin", True)
    for _ in range(6):
        st, res, _ = call(port, "POST", "/api/vision", {"on": True}, own_page(port))
        assert (st, res["code"]) == (401, "pin_required")
    assert call(port, "POST", "/api/vision", {"on": True}, own_page(port, **{"X-Pin": PIN}))[0] == 200
    assert pressed == [True]


def test_wrong_pins_lock_for_a_minute(srv, monkeypatch):
    port, pressed = srv
    monkeypatch.setitem(panel.CFG, "require_pin", True)
    st, res, _ = call(port, "POST", "/api/login", {}, own_page(port, **{"X-Pin": "é1"}))       # non-ASCII: no crash
    assert (st, res["code"]) == (401, "bad_pin")
    for _ in range(4):
        assert call(port, "POST", "/api/login", {}, own_page(port, **{"X-Pin": "000000"}))[0] == 401
    st, res, _ = call(port, "POST", "/api/login", {}, own_page(port, **{"X-Pin": PIN}))
    assert (st, res["code"]) == (429, "locked")
    assert pressed == []


def test_login_gives_a_session_for_buttons_and_downloads(srv, monkeypatch):
    port, pressed = srv
    monkeypatch.setitem(panel.CFG, "require_pin", True)
    assert call(port, "GET", "/api/ros/bag/querra-test-bag.tar")[0] == 401          # bag download needs the PIN too
    st, res, r = call(port, "POST", "/api/login", {}, own_page(port, **{"X-Pin": PIN}))
    cookie = r.getheader("Set-Cookie")
    assert st == 200 and "HttpOnly" in cookie and "SameSite=Strict" in cookie and PIN not in cookie
    jar = {"Cookie": cookie.split(";")[0]}
    assert call(port, "GET", "/api/state", headers=jar)[1]["session"] is True
    assert call(port, "GET", "/api/state")[1]["session"] is False
    assert call(port, "POST", "/api/vision", {"on": True}, own_page(port, **jar))[0] == 200
    st, data, _ = call(port, "GET", "/api/ros/bag/querra-test-bag.tar", headers=jar)
    assert st == 200 and b"meta.yaml" in data
    assert call(port, "POST", "/api/vision", {"on": True}, own_page(port, Cookie="qpanel=made-up"))[0] == 401
    for tok in panel.SESSIONS:
        panel.SESSIONS[tok] = time.time() - 1                                       # 12 hours later
    assert call(port, "POST", "/api/vision", {"on": True}, own_page(port, **jar))[0] == 401
    assert pressed == [True]


def test_pin_never_reaches_the_log(srv, monkeypatch, capfd):
    port, _ = srv
    monkeypatch.setitem(panel.CFG, "require_pin", True)
    call(port, "GET", "/api/download/field-20261201-1200.tar.gz?pin=%s" % PIN)
    err = capfd.readouterr().err
    assert "/api/download/field-20261201-1200.tar.gz?pin=***" in err and PIN not in err
