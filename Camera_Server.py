# -*- coding: utf-8 -*-
########################################################################
# Filename    : Camrea_Server.py
# Description : Starts/stops mjpg-streamer and YOLO + robot behavior.
#               Used by Main.py in the Freenove Three-wheeled Smart Car.
# Author      : Wilson Fajardo + www.freenove.com
# Modification: 2025/12/03
########################################################################

import threading
import os
import subprocess

from yolo_detector import YoloDetector
from robot_controller import RobotController


class Camera_Server(threading.Thread):
    """
    Starts mjpg-streamer and a YoloDetector thread.
    For each YOLO frame, forwards detection info to RobotController.
    """

    def __init__(self):
        super().__init__()
        self.robot = RobotController()
        self.yolo_detector: YoloDetector | None = None
        self.mjpg_started = False

    # ---- mjpg-streamer control ----

    def camera_Http_Server(self):
        """
        Start mjpg-streamer in a non-blocking way.
        Using Popen so this thread can continue and start YOLO.
        """
        print("[Camera] Starting mjpg-streamer via Start_mjpg_Streamer.sh ...")
        # Popen returns immediately; Start_mjpg_Streamer.sh handles mjpg_streamer
        subprocess.Popen(["sudo", "sh", "Start_mjpg_Streamer.sh"])
        self.mjpg_started = True

    def stop_camera_Http_Server(self):
        """
        Stop mjpg-streamer via the original stop script.
        """
        if self.mjpg_started:
            print("[Camera] Stopping mjpg-streamer via Stop_mjpg_Streamer.sh ...")
            os.system("sudo sh Stop_mjpg_Streamer.sh")
            self.mjpg_started = False

    # ---- YOLO callback ----

    def _yolo_callback(self, info: dict):
        """
        This is called from the YoloDetector thread.
        info = {
          "detected": bool,
          "boxes": [ {cls_id, conf, bbox}, ... ],
          "raw": YOLO results
        }
        """
        detected = info.get("detected", False)
        self.robot.react_to_robot(detected)

    # ---- thread main ----

    def run(self):
        print(".............Camera server starting ......")

        # 1) Start mjpg-streamer (non-blocking)
        self.camera_Http_Server()

        # 2) Start YOLO detector
        if self.yolo_detector is None:
            model_path = "/home/wilson/Desktop/robot_detector.pt"
            self.yolo_detector = YoloDetector(
                model_path=model_path,
                stream_url="http://127.0.0.1:8090/?action=stream",  # NOTE: port 8090
                conf_threshold=0.6,
                callback=self._yolo_callback,
                show_window=False,  # keep False inside PyQt app
            )
            self.yolo_detector.start()
            print(".............YOLO detection thread started ......")

        print(".............Camera server run() exiting (thread continues)...........")

    def stop(self):
        """
        Stop YOLO detection, robot, and mjpg-streamer.
        Call this from Main.py when turning the camera OFF.
        """
        print(".............Stopping Camera server + YOLO...........")

        # Stop YOLO
        if self.yolo_detector is not None:
            self.yolo_detector.stop()
            self.yolo_detector.join(timeout=2.0)
            self.yolo_detector = None

        # Stop robot + LED
        self.robot.cleanup()

        # Stop mjpg-streamer
        self.stop_camera_Http_Server()
        print(".............Camera server fully stopped...........")


class Stop_Camera_Server(threading.Thread):
    """
    Legacy class kept for compatibility with old code.
    Prefer using Camera_Server.stop().
    """

    def run(self):
        os.system("sudo sh Stop_mjpg_Streamer.sh")

