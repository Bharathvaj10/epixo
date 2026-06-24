from __future__ import annotations

import argparse
import subprocess
import time
import threading
import os
from collections import defaultdict, deque
from pathlib import Path

import cv2
from deep_sort_realtime.deepsort_tracker import DeepSort
from ultralytics import YOLO

MODEL_PATH = "Final.pt"
CLASSIFY_SCRIPT = Path("/home/alpha5/classify_once.py")
CLASSIFY_RESULT_FILE = Path("/home/alpha5/plastic_result.txt")
OUTPUT_FILE = Path("robot_coordinates.txt")
BOTTLE_TYPES_FILE = Path("bottle_types.txt")
TRIGGER_FILE = Path("/home/alpha5/nir_trigger_log.txt")
CLASSIFICATION_FILE = Path("/home/alpha5/bottle_classification.txt")

DASHBOARD_FEED_PATH = Path("/home/alpha5/Desktop/bt_detection/dashboard/static/live_feed.jpg")
DASHBOARD_FEED_TEMP_PATH = Path("/home/alpha5/Desktop/bt_detection/dashboard/static/.live_feed_temp.jpg")
DASHBOARD_FRAME_WIDTH = 640
DASHBOARD_FRAME_HEIGHT = 480
DASHBOARD_JPEG_QUALITY = 85
DASHBOARD_WRITE_FREQUENCY = 2

PICKUP_X1 = 250
PICKUP_Y1 = 120
PICKUP_X2 = 420
PICKUP_Y2 = 330

CONFIDENCE_THRESHOLD = 0.30
IMG_SIZE = 320
IOU_THRESHOLD = 0.60
MIN_BOX_WIDTH = 40
MIN_BOX_HEIGHT = 40
MAX_BOX_AREA_RATIO = 0.60
FRAME_SKIP = 2

CONFIRM_FRAMES = 3
SMOOTHING_WINDOW = 3

DEEPSORT_MAX_AGE = 30
DEEPSORT_N_INIT = 3
DEEPSORT_MAX_COSINE_DISTANCE = 0.4
WINDOW_NAME = "Bottle Tracking"

triggered_ids = set()
recorded_ids = set()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bottle detection and tracking")
    parser.add_argument("--model", default=MODEL_PATH, help="Path to the YOLO model file")
    parser.add_argument("--camera", type=int, default=0, help="Camera device index")
    parser.add_argument("--output", default=str(OUTPUT_FILE), help="Path to the output coordinates file")
    parser.add_argument("--classify-script", default=str(CLASSIFY_SCRIPT), help="Classification script to run when objects enter pickup zone")
    parser.add_argument("--classify-result", default=str(CLASSIFY_RESULT_FILE), help="Path to the classification result file")
    return parser.parse_args()


def load_model(model_path: str) -> YOLO:
    model = YOLO(model_path)
    try:
        model.fuse()
    except Exception:
        pass
    return model


def open_camera(camera_index: int) -> cv2.VideoCapture:
    api = cv2.CAP_V4L2 if hasattr(cv2, "CAP_V4L2") else cv2.CAP_ANY
    cap = cv2.VideoCapture(camera_index, api)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def filter_detections(results, frame_area: int) -> list[tuple[list[int], float, int]]:
    detections: list[tuple[list[int], float, int]] = []
    for box in results[0].boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        width = x2 - x1
        height = y2 - y1
        if width < MIN_BOX_WIDTH or height < MIN_BOX_HEIGHT:
            continue
        if width * height > frame_area * MAX_BOX_AREA_RATIO:
            continue
        detections.append(([x1, y1, width, height], float(box.conf[0]), int(box.cls[0])))
    return detections


def classify_track(track_id: int, script_path: Path, result_path: Path, classified_objects: dict[int, str]) -> None:
    if track_id in classified_objects:
        return

    if not script_path.exists():
        print(f"[ERROR] Classification script not found: {script_path}")
        classified_objects[track_id] = "UNKNOWN"
        return

    try:
        subprocess.run(["/usr/bin/python3", str(script_path)], check=True, capture_output=True, timeout=30)
    except subprocess.SubprocessError as error:
        print(f"[ERROR] Classification failed for track {track_id}: {error}")
        classified_objects[track_id] = "UNKNOWN"
        return

    try:
        result = result_path.read_text(encoding="utf-8").strip()
        classified_objects[track_id] = result or "UNKNOWN"
        print(f"[INFO] Bottle ID {track_id} -> {classified_objects[track_id]}")
        with open(BOTTLE_TYPES_FILE, "a") as f:
            f.write(f"ID:{track_id},{classified_objects[track_id]}\n")
    except Exception as error:
        print(f"[ERROR] Unable to read classification result: {error}")
        classified_objects[track_id] = "UNKNOWN"


def trigger_nir(track_id: int) -> None:
    with open(TRIGGER_FILE, "a") as f:
        f.write(f"ID:{track_id},PENDING\n")
    print(f"[INFO] Triggered NIR for Bottle ID {track_id}")


def load_classifications() -> dict[int, str]:
    results = {}
    if not CLASSIFICATION_FILE.exists():
        return results

    with open(CLASSIFICATION_FILE, "r") as f:
        for line in f:
            try:
                parts = line.strip().split(",")
                track_id = int(parts[0].split(":")[1])
                bottle_type = parts[1].split(":")[1]
                results[track_id] = bottle_type
            except:
                pass

    return results


def draw_pickup_zone(frame) -> None:
    cv2.rectangle(frame, (PICKUP_X1, PICKUP_Y1), (PICKUP_X2, PICKUP_Y2), (255, 255, 0), 2)
    cv2.putText(frame, "PICKUP ZONE", (PICKUP_X1, PICKUP_Y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)


def write_dashboard_frame_async(frame) -> None:
    """Write dashboard frame asynchronously in a thread to avoid blocking detection loop."""
    def _write():
        try:
            dashboard_frame = cv2.resize(frame, (DASHBOARD_FRAME_WIDTH, DASHBOARD_FRAME_HEIGHT), interpolation=cv2.INTER_LANCZOS4)
            encode_params = [cv2.IMWRITE_JPEG_QUALITY, DASHBOARD_JPEG_QUALITY]
            success, buffer = cv2.imencode(".jpg", dashboard_frame, encode_params)
            if success:
                with open(DASHBOARD_FEED_TEMP_PATH, "wb") as f:
                    f.write(buffer)
                os.replace(DASHBOARD_FEED_TEMP_PATH, DASHBOARD_FEED_PATH)
        except Exception as e:
            print(f"[ERROR] Dashboard frame write failed: {e}")
    
    thread = threading.Thread(target=_write, daemon=True)
    thread.start()


def write_coordinates(lines: list[str], output_file: Path) -> None:
    with output_file.open("w", encoding="utf-8") as f:
        if lines:
            f.write("\n".join(lines))
            f.write("\n")
        else:
            f.write("NO_OBJECT_IN_PICKUP_ZONE\n")


def main() -> None:
    args = parse_args()
    output_file = Path(args.output)
    classify_script = Path(args.classify_script)
    classify_result = Path(args.classify_result)

    model = load_model(args.model)
    print("[INFO] Model Loaded Successfully")

    tracker = DeepSort(max_age=DEEPSORT_MAX_AGE, n_init=DEEPSORT_N_INIT, max_cosine_distance=DEEPSORT_MAX_COSINE_DISTANCE)
    cap = open_camera(args.camera)

    if not cap.isOpened():
        print("[ERROR] Camera not found")
        return

    print("[INFO] Press Q to exit")

    prev_time = 0.0
    frame_count = 0
    cached_detections: list[tuple[list[int], float, int]] = []
    track_counter: dict[int, int] = defaultdict(int)
    track_history: dict[int, deque[tuple[int, int]]] = defaultdict(lambda: deque(maxlen=SMOOTHING_WINDOW))
    classified_objects: dict[int, str] = {}

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        frame_h, frame_w = frame.shape[:2]
        frame_area = frame_h * frame_w

        if frame_count % FRAME_SKIP == 0:
            results = model(frame, conf=CONFIDENCE_THRESHOLD, iou=IOU_THRESHOLD, imgsz=IMG_SIZE, verbose=False)
            cached_detections = filter_detections(results, frame_area)

        tracks = tracker.update_tracks(cached_detections, frame=frame)
        coordinate_lines: list[str] = []

        for track in tracks:
            if not track.is_confirmed() or track.time_since_update > 1:
                continue

            track_id = track.track_id
            track_counter[track_id] += 1
            if track_counter[track_id] < CONFIRM_FRAMES:
                continue

            classify_track(track_id, classify_script, classify_result, classified_objects)

            x1, y1, x2, y2 = map(int, track.to_ltrb())
            cx = int((x1 + x2) / 2)
            cy = int(y2 - (y2 - y1) * 0.1)
            track_history[track_id].append((cx, cy))

            avg_x = int(sum(p[0] for p in track_history[track_id]) / len(track_history[track_id]))
            avg_y = int(sum(p[1] for p in track_history[track_id]) / len(track_history[track_id]))
      
            inside_pickup = PICKUP_X1 <= avg_x <= PICKUP_X2 and PICKUP_Y1 <= avg_y <= PICKUP_Y2

            box_color = (0, 0, 255) if inside_pickup else (0, 255, 0)
            circle_color = (0, 0, 255) if inside_pickup else (255, 0, 0)
            text_color = (0, 0, 255) if inside_pickup else (0, 255, 0)

            cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
            cv2.circle(frame, (avg_x, avg_y), 5, circle_color, -1)

            display_label = f"ID:{track_id}"
            if track_id in classified_objects:
                display_label += f" | {classified_objects[track_id]}"
            cv2.putText(frame, display_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, text_color, 2)
            if inside_pickup:

                coordinate_lines.append(
                    f"ID:{track_id},X:{avg_x},Y:{avg_y}"
                )

                if track_id not in recorded_ids:

                    bottle_type = classified_objects.get(track_id, "UNKNOWN")

                    with open(BOTTLE_TYPES_FILE, "a") as f:
                        f.write(f"ID:{track_id},{bottle_type}\n")

                    recorded_ids.add(track_id)

                    print(f"[COUNTED] ID:{track_id} -> {bottle_type}")

        write_coordinates(coordinate_lines, output_file)
        #draw_pickup_zone(frame)

        current_time = time.time()
        fps = 1.0 / (current_time - prev_time) if prev_time else 0.0
        prev_time = current_time
        cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        if frame_count % DASHBOARD_WRITE_FREQUENCY == 0:
            write_dashboard_frame_async(frame)
        
        cv2.imshow(WINDOW_NAME, frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
