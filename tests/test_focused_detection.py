import cv2
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.object_detector import detector
import time

# Test YOLOv8n detection (all objects)
print("Testing YOLOv8n object detection...")
print("CPU optimized for 4GB RAM")

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cap.isOpened():
    print("Cannot open camera")
    exit()

# Load detector
if not detector.is_loaded:
    print("Loading YOLOv8n model...")
    detector.load_model()

print("Starting detection test...")
print("-" * 50)

try:
    frame_count = 0
    fps_start = time.time()
    fps_frames = 0
    fps = 0

    while frame_count < 30:  # Test for 30 frames
        ret, frame = cap.read()
        if not ret:
            print("Failed to grab frame")
            break

        frame_count += 1
        fps_frames += 1

        # Calculate FPS every second
        if time.time() - fps_start >= 1.0:
            fps = fps_frames
            fps_frames = 0
            fps_start = time.time()

        # Run detection
        detections, summary = detector.detect_objects(frame)

        print(f"Frame {frame_count:2d} | FPS: {fps} | {summary}")
        if detections:
            print(f"  Detected objects:")
            for det in detections:
                print(f"    - {det['class_name']} (conf: {det['confidence']:.2f})")

        # Draw detections
        annotated_frame = detector.draw_detections(frame, detections)

        # Add FPS display
        cv2.putText(annotated_frame, f"FPS: {fps}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # Display frame
        cv2.imshow('YOLOv8n Detection Test', annotated_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

        time.sleep(0.05)  # Small delay

except Exception as e:
    print(f"Error during detection: {e}")
    import traceback
    traceback.print_exc()

finally:
    cap.release()
    cv2.destroyAllWindows()
    print("-" * 50)
    print(f"Test completed. Processed {frame_count} frames")
