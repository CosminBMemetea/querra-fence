"""Talk to the drone: plain answers from live ROS 2 facts, as a service, as topics and as a web page.

  service  /robot/ask (querra_fence_msgs/srv/Ask)     question -> answer
  topics   /robot/chat/question, /robot/chat/answer   (std_msgs/String) every exchange, for Foxglove and bags
  page     http://<jetson>:8091                       the annotated camera, live state, the chat, spoken answers

Facts in: /detections, /detections/latency_ms, /fence/alerts (latched) and /fence/alerts/updates (refined
positions), /px4/telemetry or /sim/telemetry (the flight controller's when fresh), /fence/refly/status and
/fence/refly/report. No language model: chat.py builds every answer from those facts, so no number is invented.
The node only reads; it cannot command the drone.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import Float32, String
from vision_msgs.msg import Detection2DArray

from querra_fence_msgs.msg import FenceAlert, Telemetry
from querra_fence_msgs.srv import Ask

from . import chat
from .chat_page import PAGE


class RobotChat(Node):
    def __init__(self):
        super().__init__("robot_chat")
        port = int(self.declare_parameter("port", 8091).value)
        bind = str(self.declare_parameter("bind", "0.0.0.0").value)
        self.facts, self.lock, self.jpeg = chat.Facts(), threading.Lock(), None
        latched = QoSProfile(depth=200, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        sub = self.create_subscription
        sub(Detection2DArray, "/detections", self._on_dets, qos_profile_sensor_data)
        sub(Float32, "/detections/latency_ms", lambda m: self._locked(self.facts.on_latency, m.data), qos_profile_sensor_data)
        sub(FenceAlert, "/fence/alerts", self._on_alert, latched)
        sub(FenceAlert, "/fence/alerts/updates", self._on_alert, 10)
        for topic in ("/px4/telemetry", "/sim/telemetry"):
            sub(Telemetry, topic, self._on_tel, qos_profile_sensor_data)
        sub(String, "/fence/refly/status", self._on_refly, 10)
        sub(String, "/fence/refly/report", self._on_report, QoSProfile(depth=5, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        sub(CompressedImage, "/detections/image", self._on_image, qos_profile_sensor_data)
        self.pub_q = self.create_publisher(String, "/robot/chat/question", 10)
        self.pub_a = self.create_publisher(String, "/robot/chat/answer", 10)
        self.create_service(Ask, "/robot/ask", self._on_ask)

        node = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = self.path.split("?")[0]
                if path == "/":
                    return self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
                if path == "/frame.jpg":
                    j = node.jpeg
                    return self._send(200, j, "image/jpeg") if j else self._send(404, b"no frame yet", "text/plain")
                if path == "/state":
                    return self._send(200, json.dumps(node.state()).encode("utf-8"), "application/json")
                self._send(404, b"not found", "text/plain")

            def do_POST(self):
                if self.path.split("?")[0] != "/ask":
                    return self._send(404, b"not found", "text/plain")
                try:
                    n = min(int(self.headers.get("Content-Length", 0)), 4096)
                    q = str(json.loads(self.rfile.read(n) or b"{}").get("question", ""))[:300]
                except (ValueError, AttributeError):
                    return self._send(400, b'{"error": "bad request"}', "application/json")
                body = json.dumps({"answer": node.ask(q, via="page")}, ensure_ascii=False).encode("utf-8")
                self._send(200, body, "application/json; charset=utf-8")

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer((bind, port), Handler)
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.get_logger().info(f"talk to the drone: http://<this machine>:{port} · service /robot/ask")

    # ---------------- facts from the topics
    def _locked(self, fn, *args):
        with self.lock:
            fn(*args)

    def _on_dets(self, m):
        dets = [(d.results[0].hypothesis.class_id, d.results[0].hypothesis.score) for d in m.detections if d.results]
        self._locked(self.facts.on_detections, dets)

    def _on_alert(self, m):
        self._locked(self.facts.on_alert, int(m.id), m.class_name, m.latitude, m.longitude, float(m.max_conf),
                     int(m.frames), int(m.sightings))

    def _on_tel(self, m):
        self._locked(self.facts.on_telemetry, m.latitude, m.longitude, float(m.altitude_m), float(m.heading_deg),
                     float(m.speed_mps), m.phase, m.source)

    def _on_refly(self, m):
        try:
            self._locked(self.facts.on_refly, json.loads(m.data))
        except ValueError:
            pass

    def _on_report(self, m):
        try:
            report = json.loads(m.data)
        except ValueError:
            return
        with self.lock:
            self.facts.report = report

    def _on_image(self, m):
        self.jpeg = bytes(m.data)

    # ---------------- answers
    def ask(self, question, via):
        with self.lock:
            a = chat.answer(question, self.facts)
        self.pub_q.publish(String(data=question))
        self.pub_a.publish(String(data=a))
        self.get_logger().info(f"[{via}] Q: {question} | A: {a}")
        return a

    def _on_ask(self, req, res):
        res.answer = self.ask(req.question, via="service")
        return res

    def state(self):
        with self.lock:
            tel, n, fps = self.facts.tel(), len(self.facts.alerts), self.facts.fps()
        return dict(phase=(tel or {}).get("phase") or "", source=(tel or {}).get("source") or "", alerts=n,
                    fps=round(fps, 1))


def main():
    rclpy.init()
    node = RobotChat()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.http.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
