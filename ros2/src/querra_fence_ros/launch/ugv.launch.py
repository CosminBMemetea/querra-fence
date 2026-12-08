"""QUERRA ground robot (UGV) on ROS 2: the Gazebo forest robot on the Mac, the patrol brain on the Jetson.

  source:=tcp://<mac>:5611    tools/ugv_relay.py on the Mac (./ugv.sh starts it with the forest world)
  pose:=odom                   what the patrol drives on: odom (wheel odometry from the spawn pose, the default),
                               slam (the SLAM pose, needs slam:=mapping or slam:=localization), truth (the
                               simulator's ground truth: only to test the rest of the chain)
  slam:=off                    off | mapping (teach: build a map while patrolling, with loop closure; the map and the
                               route as the map sees it are saved to map:= when the patrol is done) | localization
                               (repeat: localise against the saved map; with pose:=slam the patrol follows the saved
                               route, map:=<...>.route.json)
  map:=/ws/maps/forest         slam_toolbox's serialized map (/ws is /ssd/querra/ros2 on the Jetson)
  patrol:=true                 drive the taught route around the enclosure as soon as it arrives
  speed:=0.8                   patrol speed, m/s
  idle_stop:=600               seconds without data from the relay after which the run stops itself (0: never)
  teach_overlap:=0             with slam:=mapping, metres to drive past the start of the loop, so the loop closes
                               while the robot moves (the saved route keeps one lap)
  detect:=false                true: the fence detector on the side camera (TensorRT, engine:=, ground-v0.3 by
                               default) and ugv_alerts, which confirms faults 5 of 8 frames 0.5 m apart and logs
                               them on the Mac for tools/ugv_eval.py
  class_conf:=fallen_post=0.5,wire_break=0.6
                               ugv_alerts' per-class thresholds (the others count from 0.7), ground-v0.3's rule;
                               with engine:=/models/ground-yolo11n-v0.2-fp16.engine pass class_conf:=fallen_post=0.5
  notify:=false               true (with detect:=true): each new alert to the phone, with its photo
                               (phone_alerts; set up with tools/notify.py, docs/phone-alerts.md)

ugv_bridge turns the relay's stream into /ugv/* topics (LiDAR point cloud, IMU, odometry, GNSS, camera, route,
fence, faults, ground truth for scoring) stamped with Gazebo's simulation time, and publishes /clock;
pointcloud_to_laserscan makes /ugv/scan, a 2D slice 0.33-1.7 m above the
ground; slam_toolbox maps or localises on it; ugv_patrol follows the route. Foxglove on :8765, on the Jetson only by
default (foxglove_address:=127.0.0.1): ssh -N -L 8765:127.0.0.1:8765 <user>@<jetson>, then ws://localhost:8765. The
bridge is read-only: no publishing, no parameters, no services.
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, Shutdown
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory("querra_fence_ros"), "config")
    slam, pose = LaunchConfiguration("slam"), LaunchConfiguration("pose")
    pose_topic = PythonExpression(["{'truth': '/ugv/ground_truth', 'slam': '/ugv/slam_pose'}.get('", pose, "', '/ugv/odom_map')"])
    slam_on = PythonExpression(["'", slam, "' in ('mapping', 'localization')"])
    save_map = PythonExpression(["'", LaunchConfiguration("map"), "' if '", slam, "' == 'mapping' else ''"])
    save_route = PythonExpression(["'", LaunchConfiguration("map"), ".route.json' if '", slam, "' == 'mapping' else ''"])
    route_file = PythonExpression(["'", LaunchConfiguration("map"), ".route.json' if '", slam, "' == 'localization' and '",
                                   pose, "' == 'slam' else ''"])
    return LaunchDescription([
        DeclareLaunchArgument("source", default_value="tcp://127.0.0.1:5611", description="tools/ugv_relay.py on the Mac"),
        DeclareLaunchArgument("pose", default_value="odom", description="odom | slam | truth"),
        DeclareLaunchArgument("slam", default_value="off", description="off | mapping | localization"),
        DeclareLaunchArgument("map", default_value="/ws/maps/forest", description="slam_toolbox serialized map (no extension)"),
        DeclareLaunchArgument("patrol", default_value="true"),
        DeclareLaunchArgument("speed", default_value="0.8"),
        DeclareLaunchArgument("teach_overlap", default_value="0.0"),
        DeclareLaunchArgument("idle_stop", default_value="600.0"),
        DeclareLaunchArgument("foxglove", default_value="true"),
        DeclareLaunchArgument("foxglove_address", default_value="127.0.0.1",
                              description="127.0.0.1: only through an SSH tunnel; 0.0.0.0: every network (no password)"),
        DeclareLaunchArgument("detect", default_value="false", description="fence detector + ugv_alerts on the side camera"),
        DeclareLaunchArgument("engine", default_value="/models/ground-yolo11n-v0.3-fp16.engine",
                              description="the ground-view detector's TensorRT engine (ml/runs/ground-v0.3)"),
        DeclareLaunchArgument("class_conf", default_value="fallen_post=0.5,wire_break=0.6",
                              description="ugv_alerts' per-class thresholds, class=conf,... "
                                          "(the others count from 0.7); ground-v0.3's rule"),
        DeclareLaunchArgument("notify", default_value="false",
                              description="with detect:=true, each new alert to the phone (phone_alerts, docs/phone-alerts.md)"),
        # the panel's topic rates, without the high-rate and bulky topics (each message costs a Python callback;
        # /map is a 14 MB occupancy grid)
        Node(package="querra_fence_ros", executable="stats", name="querra_stats", output="log",
             parameters=[{"skip_prefixes": ["/clock", "/tf", "/map", "/slam_toolbox/", "/ugv/eval/", "/ugv/trail/",
                                            "/ugv/patrol/target", "/ugv/cmd_vel", "/ugv/odom_map",
                                            "/detections/image"]}]),
        Node(package="querra_fence_ros", executable="ugv_bridge", name="ugv_bridge",
             parameters=[{"source": LaunchConfiguration("source"), "slam": slam_on,
                          "idle_stop_s": PythonExpression(["float('", LaunchConfiguration("idle_stop"), "')"])}],
             output="screen", on_exit=Shutdown(reason="ugv_bridge stopped: no data from the robot")),
        Node(package="pointcloud_to_laserscan", executable="pointcloud_to_laserscan_node", name="ugv_scan",
             remappings=[("cloud_in", "/ugv/lidar/points"), ("scan", "/ugv/scan")],
             parameters=[{"target_frame": "ugv_base_link", "transform_tolerance": 0.05,
                          "min_height": 0.05, "max_height": 1.4,          # base_link is 0.28 m up: 0.33-1.68 m above ground
                          "angle_min": -3.14159, "angle_max": 3.14159, "angle_increment": 0.00698, "scan_time": 0.1,
                          "range_min": 0.45, "range_max": 30.0, "use_inf": True, "inf_epsilon": 1.0,
                          "use_sim_time": True}], output="log"),
        Node(package="slam_toolbox", executable="async_slam_toolbox_node", name="slam_toolbox",
             condition=IfCondition(PythonExpression(["'", slam, "' == 'mapping'"])),
             parameters=[os.path.join(cfg, "ugv_slam_mapping.yaml"), {"use_sim_time": True}], output="screen"),
        Node(package="slam_toolbox", executable="localization_slam_toolbox_node", name="slam_toolbox",
             condition=IfCondition(PythonExpression(["'", slam, "' == 'localization'"])),
             parameters=[os.path.join(cfg, "ugv_slam_localization.yaml"), {"map_file_name": LaunchConfiguration("map"),
                                                                              "use_sim_time": True}],
             output="screen"),
        Node(package="querra_fence_ros", executable="ugv_patrol", name="ugv_patrol", condition=IfCondition(LaunchConfiguration("patrol")),
             parameters=[{"pose_topic": pose_topic, "speed": LaunchConfiguration("speed"), "save_map": save_map,
                          "save_route": save_route, "route_file": route_file,
                          "teach_overlap_m": PythonExpression(["float('", LaunchConfiguration("teach_overlap"), "')"])}],
             output="screen"),   # float(): "20" would reach the node as an integer and stop it
        Node(package="querra_fence_ros", executable="detector", name="fence_detector", condition=IfCondition(LaunchConfiguration("detect")),
             parameters=[{"engine": LaunchConfiguration("engine"), "image": "/ugv/camera/image_raw/compressed", "conf": 0.35}],
             output="screen"),
        Node(package="querra_fence_ros", executable="ugv_alerts", name="ugv_alerts", condition=IfCondition(LaunchConfiguration("detect")),
             parameters=[{"pose_topic": pose_topic,
                          "class_conf": ParameterValue(LaunchConfiguration("class_conf"), value_type=str)}], output="screen"),
        Node(package="querra_fence_ros", executable="phone_alerts", name="phone_alerts",
             condition=IfCondition(PythonExpression(["'", LaunchConfiguration("detect"), "'.lower() in ('true', '1') and '",
                                                     LaunchConfiguration("notify"), "'.lower() in ('true', '1')"])),
             parameters=[{"source": "ground robot", "image": "/ugv/camera/image_raw/compressed"}], output="screen"),
        Node(package="foxglove_bridge", executable="foxglove_bridge", name="foxglove_bridge", condition=IfCondition(LaunchConfiguration("foxglove")),
             parameters=[{"port": 8765, "address": LaunchConfiguration("foxglove_address"), "send_buffer_limit": 20000000,
                          "capabilities": ["connectionGraph", "assets"]}], output="log"),   # read-only
    ])
