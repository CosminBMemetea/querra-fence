"""foxglove_bridge and the chat page have no password: the launch files keep them on the Jetson and read-only.

Checked on the launch files' text, so no ROS 2 is needed: the defaults bind to 127.0.0.1 (reached through an SSH
tunnel), the bridge has no clientPublish (no commands to PX4 from Foxglove) and no parameter access, and the drone's
bridge offers one service, the chat's /robot/ask.
"""
import ast
import os
import re

LAUNCH = os.path.join(os.path.dirname(__file__), "..", "ros2", "src", "querra_fence_ros", "launch")


def source(name):
    with open(os.path.join(LAUNCH, name), encoding="utf-8") as f:
        return f.read()


def default(src, arg):
    m = re.search(r'DeclareLaunchArgument\("%s",\s*default_value="([^"]*)"' % arg, src)
    assert m, f"launch argument {arg} missing"
    return m.group(1)


def bridge_params(src):
    """The parameters dict literal of the foxglove_bridge node, with LaunchConfiguration(...) replaced by its name."""
    m = re.search(r'executable="foxglove_bridge".*?parameters=\[(\{.*?\})\]', src, re.S)
    assert m, "foxglove_bridge node missing"
    text = re.sub(r'LaunchConfiguration\("([^"]+)"\)', r'"$\1"', m.group(1))
    text = re.sub(r"#[^\n]*", "", text)
    return ast.literal_eval(text)


def test_drone_bridge_is_local_and_read_only():
    src = source("querra.launch.py")
    assert default(src, "foxglove_address") == "127.0.0.1"
    p = bridge_params(src)
    assert p["address"] == "$foxglove_address"
    assert "clientPublish" not in p["capabilities"]
    assert not {"parameters", "parametersSubscribe"} & set(p["capabilities"])
    assert p["service_whitelist"] == ["^/robot/ask$"]


def test_chat_page_is_local():
    src = source("querra.launch.py")
    assert default(src, "chat_bind") == "127.0.0.1"
    m = re.search(r'executable="robot_chat".*?parameters=\[(\{.*?\})\]', src, re.S)
    assert m and '"bind": LaunchConfiguration("chat_bind")' in m.group(1)


def test_ground_robot_bridge_is_local_and_read_only():
    src = source("ugv.launch.py")
    assert default(src, "foxglove_address") == "127.0.0.1"
    p = bridge_params(src)
    assert p["address"] == "$foxglove_address"
    assert set(p["capabilities"]) <= {"connectionGraph", "assets"}


def test_no_launch_file_binds_everything_by_default():
    for name in os.listdir(LAUNCH):
        if name.endswith(".py"):
            assert '"address": "0.0.0.0"' not in source(name), name
