import cv2
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.object_detector import detector
import time

print("Testing YOLOv4-tiny with OCR...")
print("=" * 50)

# Load detector
print("Loading detector...")
if not detector.is_loaded:
    success = detector.load_model()
    if not success:
        print("Failed to load model")
        exit()

print(f"OCR available: {detector.ocr_available}")
print("=" * 50)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cap.isOpened():
    print("Cannot open camera")
    exit()

print("\nStarting detection test...")
print("Commands:")
print("  'd' - detect objects")
print("  'o' - extract text (OCR)")
print("  'a' - full AI analysis")
print("  'q' - quit")
print("-" * 50)

try:
    frame_count = 0
    fps_start = time.time()
    fps_frames = 0
    fps = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to grab frame")
            break
        
        frame_count += 1
        fps_frames += 1
        
        # Calculate FPS
        if time.time() - fps_start >= 1.0:
            fps = fps_frames
            fps_frames = 0
            fps_start = time.time()
        
        # Display live preview
        display_frame = frame.copy()
        cv2.putText(display_frame, f"Frame: {frame_count} | FPS: {fps}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(display_frame, "Press: d=detect, o=OCR, a=AI, q=quit", (10, 60),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        cv2.imshow('YOLOv4-tiny + OCR Test', display_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('d'):
            print("\n[DETECT] Detecting objects...")
            detections, summary = detector.detect_objects(frame)
            print(f"Summary: {summary}")
            if detections:
                print(f"Found {len(detections)} objects:")
                for det in detections:
                    print(f"  - {det['class_name']} ({det['confidence']:.2f})")
                
                # Draw and show
                annotated = detector.draw_detections(frame, detections)
                cv2.imshow('Detections', annotated)
        elif key == ord('o'):
            if detector.ocr_available:
                print("\n[OCR] Extracting text...")
                text = detector._extract_text(frame)
                if text:
                    print(f"Text found: {text}")
                else:
                    print("No text detected")
            else:
                print("\n[OCR] Not available - install pytesseract")
        elif key == ord('a'):
            print("\n[AI] Full analysis with object detection + OCR...")
            result = detector.detect_with_ai_analysis(frame)
            if result:
                print(f"Objects: {result['object_list']}")
                print(f"OCR Text: {result['ocr_text']}")
                print(f"Summary: {result['summary']}")
        
        time.sleep(0.02)
            
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

finally:
    cap.release()
    cv2.destroyAllWindows()
    print("\n" + "=" * 50)
    print(f"Test completed. Processed {frame_count} frames")
