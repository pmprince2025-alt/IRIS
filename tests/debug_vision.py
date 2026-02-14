import cv2
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import the vision functions
from src import assistant

def test_vision_detection():
    print("Testing AI Vision Detection...")
    print("=" * 50)
    
    # Test with camera
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Cannot open camera")
        return
    
    print("Camera opened successfully")
    
    # Capture a few frames
    for i in range(3):
        ret, frame = cap.read()
        if not ret:
            print(f"Failed to capture frame {i+1}")
            continue
            
        print(f"\n--- Frame {i+1} ---")
        
        # Test the AI vision detection
        try:
            result = assistant.get_ai_vision_detection(frame)
            print(f"Summary: {result['summary']}")
            print(f"Objects detected: {result['objects']}")
            print(f"Number of detections: {len(result['detections'])}")
            print(f"Human count: {result['human_count']}")
            print(f"Gemini available: {result.get('gemini_available', False)}")
            
            if result['detections']:
                print("Detected objects with bounding boxes:")
                for d in result['detections']:
                    bbox = d['bbox']
                    class_name = d['class_name']
                    confidence = d['confidence']
                    print(f"  - {class_name}: {confidence:.2%} at {bbox}")
            
        except Exception as e:
            print(f"Error in vision detection: {e}")
            import traceback
            traceback.print_exc()
    
    cap.release()
    print("\n" + "=" * 50)
    print("Test completed")

if __name__ == "__main__":
    test_vision_detection()
