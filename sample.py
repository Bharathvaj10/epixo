# from ultralytics import YOLO
# import cv2
# import logging
# from deep_sort_realtime.deepsort_tracker import DeepSort

# # Logging setup
# logging.basicConfig(level=logging.INFO)

# # Initialize tracker
# tracker = DeepSort(max_age=30)

# # Load trained YOLO model
# model = YOLO("best.pt")

# # Open webcam
# cap = cv2.VideoCapture(0)

# while True:

#     ret, frame = cap.read()

#     if not ret:
#         break

#     # Run YOLO detection
#     results = model(frame)

#     # Process YOLO results
#     for r in results:

#         boxes = r.boxes

#         # Store detections for DeepSORT
#         detections = []

#         # Loop through YOLO boxes
#         for box in boxes:

#             # Class ID
#             cls = int(box.cls[0])

#             # Class name
#             class_name = model.names[cls]

#             # Confidence score
#             confidence = float(box.conf[0])

#             # DEBUG OUTPUT
#             print("Detected Class:", class_name)
#             print("Confidence:", confidence)

#             # Temporary low threshold for debugging
#             if confidence > 0.70:

#                 # Bounding box coordinates
#                 x1, y1, x2, y2 = box.xyxy[0]

#                 # Add detection to DeepSORT
#                 detections.append(
#                     (
#                         [
#                             float(x1),
#                             float(y1),
#                             float(x2 - x1),
#                             float(y2 - y1)
#                         ],
#                         confidence,
#                         class_name
#                     )
#                 )

#         # Update tracker
#         tracks = tracker.update_tracks(detections, frame=frame)

#         # Process tracks
#         for track in tracks:

#             # Ignore unconfirmed tracks
#             if not track.is_confirmed():
#                 continue

#             # Track ID
#             track_id = track.track_id

#             # Get tracked box coordinates
#             ltrb = track.to_ltrb()

#             x1, y1, x2, y2 = map(int, ltrb)

#             # Calculate center point
#             center_x = int((x1 + x2) / 2)
#             center_y = int((y1 + y2) / 2)

#             # Logging output
#             logging.info(
#                 f"Object ID: {track_id} | Coordinates: ({center_x}, {center_y})"
#             )

#             # Draw tracking box
#             cv2.rectangle(
#                 frame,
#                 (x1, y1),
#                 (x2, y2),
#                 (0, 255, 0),
#                 2
#             )

#             # Draw center point
#             cv2.circle(
#                 frame,
#                 (center_x, center_y),
#                 5,
#                 (0, 0, 255),
#                 -1
#             )

#             # Show object ID
#             cv2.putText(
#                 frame,
#                 f"ID {track_id}",
#                 (x1, y1 - 10),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.7,
#                 (0, 255, 0),
#                 2
#             )

#             # Show coordinates
#             cv2.putText(
#                 frame,
#                 f"({center_x},{center_y})",
#                 (center_x, center_y + 20),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.6,
#                 (255, 0, 0),
#                 2
#             )

#     # Show output frame
#     cv2.imshow("Bottle Tracking", frame)

#     # Press q to quit
#     if cv2.waitKey(1) & 0xFF == ord('q'):
#         break

# # Release resources
# cap.release()
# cv2.destroyAllWindows()


from ultralytics import YOLO
import cv2
import logging
from deep_sort_realtime.deepsort_tracker import DeepSort

# -----------------------------------
# LOGGING SETUP
# -----------------------------------
logging.basicConfig(level=logging.INFO)

# -----------------------------------
# LOAD YOLO MODEL
# -----------------------------------
model = YOLO("Final.pt")

# -----------------------------------
# INITIALIZE DEEPSORT TRACKER
# -----------------------------------
tracker = DeepSort(max_age=30)

# -----------------------------------
# OPEN WEBCAM
# -----------------------------------
cap = cv2.VideoCapture(2,cv2.CAP_DSHOW)

# # Reduce webcam resolution for speed
# cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
# cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

# -----------------------------------
# FRAME SKIPPING VARIABLE
# -----------------------------------
frame_count = 0

# -----------------------------------
# MAIN LOOP
# -----------------------------------
while True:

    # Read frame
    ret, frame = cap.read()

    # Camera check
    if not ret:
        print("Camera not working")
        break

    # -----------------------------------
    # FRAME SKIPPING
    # -----------------------------------
    frame_count += 1

    # Process every 2nd frame only
    if frame_count % 2 != 0:
        continue

    # -----------------------------------
    # YOLO DETECTION
    # -----------------------------------
    results = model(
        frame,
        conf=0.5,
        imgsz=128,
        verbose=False
    )

    # -----------------------------------
    # STORE DETECTIONS FOR DEEPSORT
    # -----------------------------------
    detections = []

    # Process YOLO results
    for r in results:

        boxes = r.boxes

        for box in boxes:

            # Get class ID
            cls = int(box.cls[0])

            # Get class name
            class_name = model.names[cls]

            # Get confidence
            confidence = float(box.conf[0])

            # Ignore low confidence detections
            if confidence < 0.6:
                continue

            # Bounding box coordinates
            x1, y1, x2, y2 = box.xyxy[0]

            x1 = int(x1)
            y1 = int(y1)
            x2 = int(x2)
            y2 = int(y2)

            # Convert to DeepSORT format
            detections.append(
                (
                    [
                        x1,
                        y1,
                        x2 - x1,
                        y2 - y1
                    ],
                    confidence,
                    class_name
                )
            )

    # -----------------------------------
    # UPDATE TRACKER
    # -----------------------------------
    tracks = tracker.update_tracks(
        detections,
        frame=frame
    )

    # -----------------------------------
    # DRAW TRACKS
    # -----------------------------------
    for track in tracks:

        # Ignore unconfirmed tracks
        if not track.is_confirmed():
            continue

        # Get tracking ID
        track_id = track.track_id

        # Get box coordinates
        ltrb = track.to_ltrb()

        x1, y1, x2, y2 = map(int, ltrb)

        # -----------------------------------
        # CENTER COORDINATES
        # -----------------------------------
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)

        # -----------------------------------
        # LOGGING
        # -----------------------------------
        logging.info(
            f"Object ID: {track_id} | Coordinates: ({center_x}, {center_y})"
        )

        # -----------------------------------
        # DRAW RECTANGLE
        # -----------------------------------
        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )

        # -----------------------------------
        # DRAW CENTER POINT
        # -----------------------------------
        cv2.circle(
            frame,
            (center_x, center_y),
            5,
            (0, 0, 255),
            -1
        )

        # -----------------------------------
        # SHOW OBJECT ID
        # -----------------------------------
        cv2.putText(
            frame,
            f"ID {track_id}",
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2
        )

        # -----------------------------------
        # SHOW COORDINATES
        # -----------------------------------
        cv2.putText(
            frame,
            f"({center_x},{center_y})",
            (center_x, center_y + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 0, 0),
            2
        )

    # -----------------------------------
    # SHOW OUTPUT
    # -----------------------------------
    cv2.imshow("Bottle Tracking", frame)

    # -----------------------------------
    # EXIT KEY
    # -----------------------------------
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# -----------------------------------
# RELEASE RESOURCES
# -----------------------------------
cap.release()
cv2.destroyAllWindows()