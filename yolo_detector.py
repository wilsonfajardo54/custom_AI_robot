# yolo_detector.py
import threading
import time
import cv2
from ultralytics import YOLO


class YoloDetector(threading.Thread):
    """
    Runs YOLO on frames from an mjpg-streamer URL in a background thread.
    Calls a callback with detection info for each frame and optionally
    shows a debug window with overlays.
    """

    def __init__(
        self,
        model_path: str,
        stream_url: str = "http://127.0.0.1:8090/?action=stream",
        conf_threshold: float = 0.6,
        callback=None,
        show_window: bool = True,
    ):
        super().__init__(daemon=True)
        self.model_path = model_path
        self.stream_url = stream_url
        self.conf_threshold = conf_threshold
        self.callback = callback
        self.show_window = show_window

        self._running = False

        # Load YOLO model once
        self.model = YOLO(self.model_path)

    def stop(self):
        """Signal the thread to stop."""
        self._running = False

    def run(self):
        self._running = True
        print(f"[YOLO] Starting detection from {self.stream_url}")

        cap = None

        # Try to connect to the stream until it works or we stop
        while self._running:
            cap = cv2.VideoCapture(self.stream_url)
            if cap.isOpened():
                print("[YOLO] Connected to video stream")
                break
            print("[YOLO] Waiting for video stream...")
            cap.release()
            time.sleep(1.0)

        if not self._running:
            print("[YOLO] Stopped before connecting to stream")
            return

        # Create debug window once if enabled
        if self.show_window:
            cv2.namedWindow("Robot YOLO Debug", cv2.WINDOW_NORMAL)
            try:
                cv2.startWindowThread()
            except AttributeError:
                pass

        while self._running:
            ret, frame = cap.read()
            if not ret:
                print("[YOLO] WARNING: Failed to read frame, retrying...")
                time.sleep(0.1)
                continue

            # Run YOLO – keep imgsz small for Pi
            results = self.model(frame, imgsz=320, device="cpu", verbose=False)

            detected = False
            det_boxes = []

            for r in results:
                for box in r.boxes:
                    conf = float(box.conf[0])
                    cls_id = int(box.cls[0])

                    if conf < self.conf_threshold:
                        continue

                    detected = True
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    det_boxes.append(
                        {
                            "cls_id": cls_id,
                            "conf": conf,
                            "bbox": (x1, y1, x2, y2),
                        }
                    )

            info = {
                "detected": detected,
                "boxes": det_boxes,
                "raw": results,
            }

            # Call user callback with detection info
            if self.callback is not None:
                try:
                    self.callback(info)
                except Exception as e:
                    print("[YOLO] Callback error:", e)

            # Debug visualization window
            if self.show_window:
                # Draw boxes and labels on frame
                for box in det_boxes:
                    x1, y1, x2, y2 = box["bbox"]
                    x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                    conf = box["conf"]
                    cls_id = box["cls_id"]
                    label = self.model.names.get(cls_id, str(cls_id))

                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(
                        frame,
                        f"{label} {conf:.2f}",
                        (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 0),
                        1,
                    )

                cv2.imshow("Robot YOLO Debug", frame)
                # If you press 'q' in this window, stop YOLO thread
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self._running = False

            time.sleep(0.05)

        if cap is not None:
            cap.release()
        if self.show_window:
            cv2.destroyAllWindows()
        print("[YOLO] Detection loop stopped")


