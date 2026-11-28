"""Non-verbal visual indicator analyzer using OpenCV and MediaPipe.

Only evaluates visible framing, head position, camera orientation, and basic posture.
Does not claim to detect actual emotions or internal confidence.
"""

from __future__ import annotations

import base64
import logging
import os
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")

DISCLAIMER = (
    "Non-verbal analysis measures visible camera indicators only (face visibility, "
    "head framing, approximate head direction toward the camera, and basic posture. "
    "It does not measure exact eye gaze or detect emotions or true confidence."
)


def _face_box_is_fully_in_frame(
    left: float,
    top: float,
    right: float,
    bottom: float,
) -> bool:
    return left > 0.0 and top > 0.0 and right < 1.0 and bottom < 1.0


try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore

try:
    import mediapipe as mp  # type: ignore
except Exception:  # pragma: no cover
    mp = None  # type: ignore


class NonVerbalAnalyzer:
    """Lazy-initialized analyzer supporting MediaPipe Tasks/Solutions + OpenCV fallback."""

    def __init__(self) -> None:
        self._initialized = False
        self._face_cascade = None
        self._eye_cascade = None
        self._mp_face = None
        self._mp_pose = None
        self._tasks_face = None
        self._tasks_pose = None
        self._engine_name = "Unavailable"

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        self._initialized = True

        if cv2 is None:
            self._engine_name = "Basic Fallback (OpenCV unavailable)"
            return

        try:
            face_xml = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            eye_xml = cv2.data.haarcascades + "haarcascade_eye.xml"
            face_c = cv2.CascadeClassifier(face_xml)
            eye_c = cv2.CascadeClassifier(eye_xml)
            if not face_c.empty():
                self._face_cascade = face_c
            if not eye_c.empty():
                self._eye_cascade = eye_c
        except Exception as exc:
            logger.warning("OpenCV cascade init failed: %s", exc)

        # 1. Try modern MediaPipe Tasks API (MediaPipe 1.x / 0.10+) using local models/
        face_model = os.path.join(MODELS_DIR, "blaze_face_short_range.tflite")
        pose_model = os.path.join(MODELS_DIR, "pose_landmarker_lite.task")
        if mp is not None and hasattr(mp, "tasks"):
            try:
                from mediapipe.tasks import python as mp_python  # type: ignore
                from mediapipe.tasks.python import vision  # type: ignore

                if os.path.isfile(face_model):
                    face_opts = vision.FaceDetectorOptions(
                        base_options=mp_python.BaseOptions(model_asset_path=face_model),
                        min_detection_confidence=0.55,
                    )
                    self._tasks_face = vision.FaceDetector.create_from_options(face_opts)

                if os.path.isfile(pose_model):
                    pose_opts = vision.PoseLandmarkerOptions(
                        base_options=mp_python.BaseOptions(model_asset_path=pose_model),
                        min_pose_detection_confidence=0.5,
                    )
                    self._tasks_pose = vision.PoseLandmarker.create_from_options(pose_opts)

                if self._tasks_face is not None or self._tasks_pose is not None:
                    self._engine_name = "MediaPipe + OpenCV"
                    return
            except Exception as exc:
                logger.warning("MediaPipe Tasks init failed: %s", exc)
                self._tasks_face = None
                self._tasks_pose = None

        # 2. Try legacy MediaPipe solutions API if available
        if mp is not None and hasattr(mp, "solutions"):
            try:
                self._mp_face = mp.solutions.face_detection.FaceDetection(
                    model_selection=0, min_detection_confidence=0.55
                )
                self._mp_pose = mp.solutions.pose.Pose(
                    static_image_mode=True,
                    model_complexity=0,
                    min_detection_confidence=0.5,
                )
                self._engine_name = "MediaPipe + OpenCV"
                return
            except Exception as exc:
                logger.warning("MediaPipe solutions init failed, falling back to OpenCV: %s", exc)
                self._mp_face = None
                self._mp_pose = None

        # 3. OpenCV Haar Cascade fallback
        if self._face_cascade is not None:
            self._engine_name = "OpenCV Basic Analysis"
        else:
            self._engine_name = "Basic Fallback"

    def _disable_mediapipe(self, error: Exception) -> None:
        logger.warning("MediaPipe frame analysis failed; using OpenCV fallback: %s", error)
        self._tasks_face = None
        self._tasks_pose = None
        self._mp_face = None
        self._mp_pose = None
        self._engine_name = (
            "OpenCV Basic Analysis"
            if self._face_cascade is not None
            else "Basic Fallback (MediaPipe runtime failure)"
        )

    @property
    def engine_name(self) -> str:
        self._ensure_initialized()
        return self._engine_name

    def analyze_frame_base64(self, image_data_url: str) -> dict[str, Any]:
        """Analyze a single base64 JPEG/PNG frame from the browser webcam."""
        self._ensure_initialized()
        if cv2 is None or not image_data_url:
            return {
                "analyzed": False,
                "engine": self._engine_name,
                "face_visible": False,
                "facing_camera": False,
                "head_centered": False,
                "posture_aligned": None,
                "head_offset": None,
                "shoulder_tilt": None,
            }

        try:
            encoded = image_data_url.split(",", 1)[1] if "," in image_data_url else image_data_url
            raw_bytes = base64.b64decode(encoded)
            arr = np.frombuffer(raw_bytes, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        except Exception:
            return {
                "analyzed": False,
                "engine": self._engine_name,
                "face_visible": False,
                "facing_camera": False,
                "head_centered": False,
                "posture_aligned": None,
                "head_offset": None,
                "shoulder_tilt": None,
            }

        if frame is None or frame.size == 0:
            return {
                "analyzed": False,
                "engine": self._engine_name,
                "face_visible": False,
                "facing_camera": False,
                "head_centered": False,
                "posture_aligned": None,
                "head_offset": None,
                "shoulder_tilt": None,
            }

        return self.analyze_bgr_frame(frame)

    def analyze_bgr_frame(self, frame: np.ndarray) -> dict[str, Any]:
        """Run facial visibility, head framing, orientation, and posture checks on an image."""
        self._ensure_initialized()
        height, width = frame.shape[:2]
        rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        face_visible = False
        face_fully_visible = False
        facing_camera = False
        head_centered = False
        head_offset = None
        face_box = None

        # A. MediaPipe Tasks FaceDetector
        if self._tasks_face is not None and mp is not None:
            try:
                mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                face_res = self._tasks_face.detect(mp_img)
                if face_res and face_res.detections:
                    det = face_res.detections[0]
                    bbox = det.bounding_box
                    cx = (bbox.origin_x + bbox.width / 2.0) / max(1, width)
                    cy = (bbox.origin_y + bbox.height / 2.0) / max(1, height)
                    face_visible = True
                    face_fully_visible = _face_box_is_fully_in_frame(
                        bbox.origin_x / max(1, width),
                        bbox.origin_y / max(1, height),
                        (bbox.origin_x + bbox.width) / max(1, width),
                        (bbox.origin_y + bbox.height) / max(1, height),
                    )
                    head_offset = round(float(abs(cx - 0.5)), 3)
                    head_centered = abs(cx - 0.5) <= 0.18 and 0.18 <= cy <= 0.72

                    kps = getattr(det, "keypoints", None) or []
                    if len(kps) >= 3:
                        right_eye_x = kps[0].x
                        left_eye_x = kps[1].x
                        nose_x = kps[2].x
                        eye_mid = (right_eye_x + left_eye_x) / 2.0
                        eye_span = max(0.02, abs(left_eye_x - right_eye_x))
                        yaw_ratio = abs(nose_x - eye_mid) / eye_span
                        facing_camera = yaw_ratio <= 0.35 and head_centered
                    else:
                        facing_camera = head_centered
            except Exception as exc:
                self._disable_mediapipe(exc)

        # B. Legacy MediaPipe FaceDetection
        elif self._mp_face is not None:
            try:
                face_res = self._mp_face.process(rgb)
                if face_res and face_res.detections:
                    det = face_res.detections[0]
                    bbox = det.location_data.relative_bounding_box
                    cx = bbox.xmin + bbox.width / 2.0
                    cy = bbox.ymin + bbox.height / 2.0
                    face_visible = True
                    face_fully_visible = _face_box_is_fully_in_frame(
                        bbox.xmin,
                        bbox.ymin,
                        bbox.xmin + bbox.width,
                        bbox.ymin + bbox.height,
                    )
                    head_offset = round(float(abs(cx - 0.5)), 3)
                    head_centered = abs(cx - 0.5) <= 0.18 and 0.18 <= cy <= 0.72

                    kps = det.location_data.relative_keypoints
                    if len(kps) >= 3:
                        right_eye_x = kps[0].x
                        left_eye_x = kps[1].x
                        nose_x = kps[2].x
                        eye_mid = (right_eye_x + left_eye_x) / 2.0
                        eye_span = max(0.02, abs(left_eye_x - right_eye_x))
                        yaw_ratio = abs(nose_x - eye_mid) / eye_span
                        facing_camera = yaw_ratio <= 0.35 and head_centered
                    else:
                        facing_camera = head_centered
            except Exception as exc:
                self._disable_mediapipe(exc)

        # C. OpenCV Haar Cascade fallback
        if not face_visible and self._face_cascade is not None:
            faces = self._face_cascade.detectMultiScale(
                gray, scaleFactor=1.15, minNeighbors=5, minSize=(48, 48)
            )
            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
                face_box = (x, y, w, h)
                face_visible = True
                face_fully_visible = _face_box_is_fully_in_frame(
                    x / max(1, width),
                    y / max(1, height),
                    (x + w) / max(1, width),
                    (y + h) / max(1, height),
                )
                cx = (x + w / 2.0) / max(1, width)
                cy = (y + h / 2.0) / max(1, height)
                head_offset = round(float(abs(cx - 0.5)), 3)
                head_centered = abs(cx - 0.5) <= 0.18 and 0.18 <= cy <= 0.72

                if self._eye_cascade is not None:
                    roi_gray = gray[y : y + int(h * 0.65), x : x + w]
                    eyes = self._eye_cascade.detectMultiScale(roi_gray, scaleFactor=1.1, minNeighbors=4)
                    facing_camera = len(eyes) >= 1 and head_centered
                else:
                    facing_camera = head_centered

        # Basic posture via MediaPipe PoseLandmarker (Tasks or legacy)
        posture_aligned: bool | None = None
        shoulder_tilt: float | None = None
        if self._tasks_pose is not None and mp is not None:
            try:
                mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                pose_res = self._tasks_pose.detect(mp_img)
                if pose_res and pose_res.pose_landmarks:
                    lms = pose_res.pose_landmarks[0]
                    if len(lms) > 12:
                        left_sh = lms[11]
                        right_sh = lms[12]
                        vis_l = getattr(left_sh, "visibility", 1.0)
                        vis_r = getattr(right_sh, "visibility", 1.0)
                        if (vis_l is None or vis_l > 0.45) and (vis_r is None or vis_r > 0.45):
                            tilt = abs(left_sh.y - right_sh.y)
                            shoulder_tilt = round(float(tilt), 3)
                            shoulder_mid_x = (left_sh.x + right_sh.x) / 2.0
                            posture_aligned = tilt <= 0.055 and abs(shoulder_mid_x - 0.5) <= 0.2
            except Exception as exc:
                self._disable_mediapipe(exc)
        elif self._mp_pose is not None:
            try:
                pose_res = self._mp_pose.process(rgb)
                if pose_res and pose_res.pose_landmarks:
                    lms = pose_res.pose_landmarks.landmark
                    left_sh = lms[11]
                    right_sh = lms[12]
                    if left_sh.visibility > 0.45 and right_sh.visibility > 0.45:
                        tilt = abs(left_sh.y - right_sh.y)
                        shoulder_tilt = round(float(tilt), 3)
                        shoulder_mid_x = (left_sh.x + right_sh.x) / 2.0
                        posture_aligned = tilt <= 0.055 and abs(shoulder_mid_x - 0.5) <= 0.2
            except Exception as exc:
                self._disable_mediapipe(exc)

        if posture_aligned is None and face_visible:
            posture_aligned = head_centered

        return {
            "analyzed": True,
            "engine": self._engine_name,
            "face_visible": bool(face_visible),
            "face_fully_visible": bool(face_fully_visible),
            "facing_camera": bool(facing_camera),
            "head_centered": bool(head_centered),
            "posture_aligned": posture_aligned,
            "head_offset": head_offset,
            "shoulder_tilt": shoulder_tilt,
            "has_face_box": face_box is not None,
        }


def aggregate_nonverbal_metrics(
    frame_results: list[dict[str, Any]],
    mode: str = "Live",
) -> dict[str, Any]:
    """Summarize sampled webcam frames into clear non-verbal communication indicators."""
    valid_frames = [f for f in frame_results if f.get("analyzed")]

    if mode == "Demo":
        return {
            "available": True,
            "mode": "Demo / Simulated",
            "engine": "Demo Simulation (no live camera required)",
            "frames_analyzed": len(valid_frames) or 6,
            "face_visibility_pct": 95.0,
            "facing_camera_pct": 90.0,
            "head_position": "Well-centered",
            "posture_status": "Upright and level",
            "nonverbal_score": 88.0,
            "suggestions": [
                "Demo mode simulated steady framing and upright posture; try a live webcam session for real-time tracking.",
            ],
            "disclaimer": DISCLAIMER,
        }

    if not valid_frames:
        return {
            "available": False,
            "mode": "Camera Off / Unavailable",
            "engine": "None (microphone/text-only session)",
            "frames_analyzed": 0,
            "face_visibility_pct": 0.0,
            "facing_camera_pct": 0.0,
            "head_position": "Not measured",
            "posture_status": "Not measured",
            "nonverbal_score": 0.0,
            "suggestions": [
                "Enable your webcam during practice to receive feedback on face visibility, framing, and posture.",
            ],
            "disclaimer": DISCLAIMER,
        }

    total = len(valid_frames)
    engine = valid_frames[-1].get("engine", "OpenCV Basic Analysis")
    face_vis_pct = round(100.0 * sum(1 for f in valid_frames if f.get("face_visible")) / total, 1)
    facing_pct = round(100.0 * sum(1 for f in valid_frames if f.get("facing_camera")) / total, 1)
    centered_pct = round(100.0 * sum(1 for f in valid_frames if f.get("head_centered")) / total, 1)

    posture_frames = [f for f in valid_frames if f.get("posture_aligned") is not None]
    posture_pct = (
        round(100.0 * sum(1 for f in posture_frames if f.get("posture_aligned")) / len(posture_frames), 1)
        if posture_frames
        else centered_pct
    )

    if centered_pct >= 75:
        head_position = "Well-centered"
    elif centered_pct >= 45:
        head_position = "Slightly off-center at times"
    else:
        head_position = "Needs better camera centering"

    if posture_pct >= 75:
        posture_status = "Level and upright"
    elif posture_pct >= 45:
        posture_status = "Minor leaning / tilt noticed"
    else:
        posture_status = "Uneven framing or posture"

    nonverbal_score = round(
        0.30 * face_vis_pct
        + 0.30 * facing_pct
        + 0.20 * centered_pct
        + 0.20 * posture_pct,
        1,
    )

    suggestions: list[str] = []
    if face_vis_pct < 75:
        suggestions.append("Improve front lighting and sit closer to the center of the webcam frame.")
    if facing_pct < 75:
        suggestions.append("Look toward the webcam lens when answering rather than looking away for long stretches.")
    if centered_pct < 75:
        suggestions.append("Adjust your laptop or camera height so your head sits comfortably in the upper-middle frame.")
    if posture_pct < 75:
        suggestions.append("Keep your shoulders relaxed and level while sitting upright.")
    if not suggestions:
        suggestions.append("Good camera framing and steady head alignment throughout your answers.")

    return {
        "available": True,
        "mode": "Live Webcam Analysis",
        "engine": engine,
        "frames_analyzed": total,
        "face_visibility_pct": face_vis_pct,
        "facing_camera_pct": facing_pct,
        "head_position": head_position,
        "posture_status": posture_status,
        "nonverbal_score": nonverbal_score,
        "suggestions": suggestions,
        "disclaimer": DISCLAIMER,
    }


analyzer = NonVerbalAnalyzer()
