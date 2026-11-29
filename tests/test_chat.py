"""robot_chat's plain answers (ros2/src/querra_fence_ros/querra_fence_ros/chat.py): facts in, sentences out."""
from querra_fence_ros import chat

LAT, LON = 45.6941, 21.4602          # the mission's home
NOW = 1000.0


def facts_flying(phase="inspection", source="sim"):
    f = chat.Facts()
    f.on_telemetry(LAT, LON, 12.0, 90.0, 5.0, phase, source, t=NOW - 0.5)
    return f


def test_no_facts_says_so_instead_of_guessing():
    f = chat.Facts()
    assert chat.answer("What do you see?", f, NOW) == "I'm not getting camera frames right now."
    assert chat.answer("Where are you?", f, NOW) == "I don't have a position right now."
    assert chat.answer("What have you found?", f, NOW).startswith("No confirmed fault yet.")
    assert "isn't running" in chat.answer("How fast is the detector?", f, NOW)


def test_see_counts_things_and_faults_in_the_newest_frame():
    f = facts_flying()
    f.on_detections([("post", 0.9), ("post", 0.8), ("post", 0.7), ("wire", 0.9), ("wire", 0.8)], t=NOW - 0.1)
    a = chat.answer("What do you see?", f, NOW)
    assert a == "From 12 m, facing east: I see 3 posts and 2 wires. No fault in view."
    f.on_detections([("post", 0.9), ("wire_break", 0.82)], t=NOW - 0.1)
    a = chat.answer("what's in front of you", f, NOW)
    assert "1 post" in a and "a broken wire (confidence 0.82)" in a and "5 of the last 8 frames" in a


def test_old_frames_count_as_no_frames():
    f = facts_flying()
    f.on_detections([("post", 0.9)], t=NOW - 10)
    assert chat.answer("What do you see?", f, NOW) == "I'm not getting camera frames right now."


def test_found_lists_alerts_with_distance_and_direction_from_the_drone():
    f = facts_flying()
    north_100m = LAT + 100 / chat.M_LAT
    f.on_alert(1, "wire_break", north_100m, LON, 0.83, 5, 5)
    f.on_alert(2, "branch", LAT, LON, 0.81, 5, 7)
    a = chat.answer("What have you found?", f, NOW)
    assert a.startswith("I've confirmed 2 faults: a broken wire 100 m north of me and a branch on the wires right below me.")


def test_where_is_a_fault_uses_the_refined_position():
    f = facts_flying()
    f.on_alert(1, "wire_break", LAT + 0.001, LON, 0.76, 5, 5)
    east_50m = LON + 50 / (chat.M_LAT * 0.6990)        # cos(45.69 deg) is about 0.699
    f.on_alert(1, "wire_break", LAT, east_50m, 0.70, 5, 40)   # an update: refined position, more sightings
    a = chat.answer("Where is the broken wire?", f, NOW)
    assert "Alert 1, a broken wire" in a and "50 m east of me" in a
    assert "Seen 40 times, best confidence 0.76" in a
    assert chat.answer("where's the fallen post", f, NOW) == "I haven't confirmed a fallen post."


def test_where_are_you_and_status():
    f = facts_flying(phase="inspection", source="px4")
    a = chat.answer("Where are you?", f, NOW)
    assert a.startswith("I'm at 45.69410, 21.46020, 12 m above the ground, facing east, at 5.0 m/s.")
    assert "flying the inspection along the fence" in a and "flight controller's own position" in a
    assert chat.answer("What are you doing?", f, NOW) == \
        "I'm flying the inspection along the fence. No fault confirmed so far."


def test_flight_controller_pose_wins_over_the_simulator_while_fresh():
    f = chat.Facts()
    f.on_telemetry(LAT, LON, 12.0, 0.0, 0.0, "inspection", "sim", t=NOW - 0.2)
    f.on_telemetry(LAT, LON, 6.0, 0.0, 0.0, "offboard", "px4", t=NOW - 0.2)
    assert f.tel(NOW)["source"] == "px4"
    f.on_telemetry(LAT, LON, 6.0, 0.0, 0.0, "offboard", "px4", t=NOW - 10)
    assert f.tel(NOW)["source"] == "sim"


def test_refly_status_and_report():
    f = facts_flying(phase="offboard", source="px4")
    f.on_refly({"state": "hover", "id": 3, "cls": "branch"}, t=NOW - 1)
    assert chat.answer("What are you doing?", f, NOW).startswith(
        "I'm hovering over alert 3, a branch on the wires, counting the frames that see it.")
    f.report = {"altitude_m": 6.0, "results": [
        {"id": 3, "class": "branch", "verdict": "verified", "frames": 76, "hits": 76},
        {"id": 1, "class": "wire_break", "verdict": "not seen up close", "frames": 70, "hits": 10}]}
    a = chat.answer("Did you verify them?", f, NOW)
    assert a == ("On the re-fly I checked 2 from 6 m: a branch on the wires verified (76 of 76 frames) and "
                 "a broken wire: not seen up close.")


def test_refly_not_run_explains_what_it_would_do():
    a = chat.answer("did you do the re-fly?", facts_flying(), NOW)
    assert a.startswith("I haven't re-flown anything on this flight.")


def test_detector_speed_from_frame_times_and_latency():
    f = chat.Facts()
    for i in range(16):
        f.on_detections([], t=NOW - 1.0 + i / 15)
    for ms in (25, 26, 27):
        f.on_latency(ms)
    assert chat.answer("How fast is the detector?", f, NOW) == \
        "The detector runs on this Jetson at 15 frames per second, about 26 ms per frame: YOLO11n on TensorRT, in half precision."


def test_help_and_unknown_questions_list_what_it_can_answer():
    f = chat.Facts()
    assert chat.answer("What can you do?", f, NOW).startswith("I can tell you what I see right now")
    assert chat.answer("Sing me a song", f, NOW).startswith("I didn't catch that. I can tell you")
    assert chat.answer("", f, NOW).startswith("Ask me what I see")
