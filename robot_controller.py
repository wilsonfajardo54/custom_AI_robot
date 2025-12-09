# robot_controller.py
"""
RobotController for Freenove Three-wheeled Smart Car (shield-based).

Uses mDev.mdev to:
- Control motors (move forward / backward / stop)
- Read ultrasonic distance
- Control RGB LED
- Apply behavior tied to YOLO detections

Behavior:
- If NO robot detected:
    - LED OFF
    - Motors STOP
- If robot detected:
    - LED RED
    - If distance < 15 cm: drive FORWARD (attack)
    - If 15 <= distance < 20 cm: drive BACKWARD
    - Else: STOP
"""

import time

from mDev import mdev  # uses the global mdev instance from mDev.py

# ---------- Behavior thresholds (in cm) ----------
ATTACK_DIST = 15.0       # < 15 cm → attack (forward)
BACK_OFF_MIN = 15.0      # 15 cm inclusive
BACK_OFF_MAX = 20.0      # < 20 cm → back off

# ---------- Motor speed config ----------
# mdev.move(left_pwm, right_pwm, steering_angle)
# In mDev "motor" demo they ramp 0..1000, so we stay in that range.
DEFAULT_SPEED = 600      # reasonable mid-high speed (0–1000)
STEERING_CENTER = 90     # straight ahead


class RobotController:
    def __init__(self):
        print("[ROBOT] RobotController initialized (using mDev shield).")
        # Immediately stop everything and turn off LED
        self.stop()
        self.set_led_color(0, 0, 0)

    # =========================
    # ==== LED CONTROL ========
    # =========================
    def set_led_color(self, r: int, g: int, b: int):
        """
        Set RGB LED via shield IO pins using mdev.setLed(R, G, B).

        r, g, b: integers (0 or >0)
        Internally mapped to 1/0 as Freenove expects:
          1 = ON, 0 = OFF
        """
        R = 1 if r > 0 else 0
        G = 1 if g > 0 else 0
        B = 1 if b > 0 else 0

        print(f"[LED] Set color R={R} G={G} B={B}")
        try:
            mdev.setLed(R, G, B)
        except Exception as e:
            print("[LED] Error calling mdev.setLed:", e)

    # =========================
    # === DISTANCE SENSOR ====
    # =========================
    def get_distance_cm(self):
        """
        Reads ultrasonic distance from shield via mdev.getSonic().
        Returns distance in cm, or None if invalid.
        """
        try:
            distance = mdev.getSonic()   # already in cm per mDev.py
            # mDev example prints "Sonic: %.2f cm"
            if distance <= 0:
                return None
            return float(distance)
        except Exception as e:
            print("[ULTRASONIC] Error reading distance:", e)
            return None

    # =========================
    # ==== MOTOR CONTROL ======
    # =========================
    def drive_forward(self, speed: int = DEFAULT_SPEED):
        """
        Drive forward using shield movement:
        mdev.move(left_pwm, right_pwm, steering_angle)
        Positive values → forward, negative → backward.
        """
        print(f"[MOTOR] Driving FORWARD at speed {speed}")
        try:
            mdev.move(speed, speed, STEERING_CENTER)
        except Exception as e:
            print("[MOTOR] Error in drive_forward:", e)

    def drive_backward(self, speed: int = DEFAULT_SPEED):
        """
        Drive backward using negative PWM.
        """
        print(f"[MOTOR] Driving BACKWARD at speed {speed}")
        try:
            mdev.move(-speed, -speed, STEERING_CENTER)
        except Exception as e:
            print("[MOTOR] Error in drive_backward:", e)

    def stop(self):
        """
        Stop motors by setting PWM to zero.
        """
        print("[MOTOR] STOP")
        try:
            mdev.move(0, 0, STEERING_CENTER)
        except Exception as e:
            print("[MOTOR] Error in stop:", e)

    # =========================
    # ==== YOLO CALLBACK ======
    # =========================
    def react_to_robot(self, detected: bool):
        """
        Main behavior logic called from YOLO callback.

        detected:
          True  -> YOLO sees at least one robot in the frame
          False -> nothing detected
        """
        print("[ROBOT] react_to_robot() called")

        if not detected:
            print("[ROBOT] No robot detected → LED OFF, STOP")
            self.set_led_color(0, 0, 0)
            self.stop()
            return

        # Robot detected
        print("[ROBOT] Robot detected → LED RED")
        self.set_led_color(255, 0, 0)

        distance_cm = self.get_distance_cm()
        if distance_cm is None:
            print("[ROBOT] Distance read FAILED → STOP (safety)")
            self.stop()
            return

        print(f"[ROBOT] Distance: {distance_cm:.1f} cm")

        if distance_cm < ATTACK_DIST:
            print("[ROBOT] ACTION: ATTACK → driving FORWARD")
            self.drive_forward(speed=DEFAULT_SPEED)

        elif BACK_OFF_MIN <= distance_cm < BACK_OFF_MAX:
            print("[ROBOT] ACTION: BACK OFF → driving BACKWARD")
            self.drive_backward(speed=DEFAULT_SPEED)

        else:
            print("[ROBOT] ACTION: HOLD → STOP")
            self.stop()

    # =========================
    # ==== CLEANUP ============
    # =========================
    def cleanup(self):
        """
        Called when shutting down the camera server.
        """
        print("[ROBOT] Cleanup: stopping motors and turning off LED")
        self.stop()
        self.set_led_color(0, 0, 0)
        # No GPIO cleanup needed here, shield is I2C-based via mdev.
