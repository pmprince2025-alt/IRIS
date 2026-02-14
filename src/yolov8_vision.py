import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional
import time
import os
import requests

class YOLOv8Detector:
    """
    YOLOv8 Nano (yolov8n) Object Detector
    Fast, lightweight, and accurate for real-time applications
    """
    
    def __init__(self, confidence_threshold: float = 0.4):
        self.model = None
        self.confidence_threshold = confidence_threshold
        self.is_loaded = False
        self.class_names = []
        
        # Colors for different classes (BGR format for OpenCV)
        self.colors = [
            (0, 255, 0),    # Green
            (255, 0, 0),    # Blue
            (0, 0, 255),    # Red
            (255, 255, 0),  # Cyan
            (255, 0, 255),  # Magenta
            (0, 255, 255),  # Yellow
            (128, 0, 128),  # Purple
            (255, 165, 0),  # Orange
            (0, 128, 128),  # Teal
            (128, 128, 0),  # Olive
        ]
        
    def load_model(self) -> bool:
        """Load YOLOv8n model using ultralytics"""
        try:
            print("Loading YOLOv8n (Nano) model...")
            
            # Import ultralytics here to avoid loading if not needed
            from ultralytics import YOLO
            
            # Download and load YOLOv8n (nano) - smallest and fastest
            # This will auto-download the model on first run
            self.model = YOLO('yolov8n.pt')
            
            # Get class names from model
            self.class_names = self.model.names
            
            self.is_loaded = True
            print(f"YOLOv8n model loaded successfully")
            print(f"Available classes: {len(self.class_names)}")
            return True
            
        except Exception as e:
            print(f"Error loading YOLOv8n model: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def detect_objects(self, frame: np.ndarray) -> Tuple[List[Dict], str]:
        """
        Detect objects in a frame using YOLOv8n
        
        Returns:
            detections: List of detection dictionaries
            summary: Human-readable summary string
        """
        if not self.is_loaded or self.model is None:
            return [], "Model not loaded"
        
        try:
            # Run YOLOv8 inference
            results = self.model(frame, conf=self.confidence_threshold, verbose=False)
            
            detections = []
            detected_objects = []
            
            # Process results
            for result in results:
                boxes = result.boxes
                
                for box in boxes:
                    # Get box coordinates
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                    
                    # Get confidence and class
                    confidence = float(box.conf[0])
                    class_id = int(box.cls[0])
                    class_name = self.class_names[class_id]
                    
                    detection = {
                        'bbox': (x1, y1, x2, y2),
                        'confidence': confidence,
                        'class_id': class_id,
                        'class_name': class_name
                    }
                    
                    detections.append(detection)
                    detected_objects.append(class_name)
            
            # Generate summary
            if detected_objects:
                object_counts = {}
                for obj in detected_objects:
                    object_counts[obj] = object_counts.get(obj, 0) + 1
                
                summary_parts = []
                for obj, count in object_counts.items():
                    if count == 1:
                        summary_parts.append(f"a {obj}")
                    else:
                        summary_parts.append(f"{count} {obj}s")
                
                if len(summary_parts) == 1:
                    summary = f"I see {summary_parts[0]}"
                elif len(summary_parts) == 2:
                    summary = f"I see {summary_parts[0]} and {summary_parts[1]}"
                else:
                    summary = f"I see {', '.join(summary_parts[:-1])}, and {summary_parts[-1]}"
            else:
                summary = "No objects detected"
            
            return detections, summary
            
        except Exception as e:
            print(f"Detection error: {e}")
            import traceback
            traceback.print_exc()
            return [], "Detection error"
    
    def get_detection_data(self, frame: np.ndarray) -> Dict:
        """
        Get structured detection data for AI enhancement
        """
        detections, summary = self.detect_objects(frame)
        
        # Count objects by class
        object_counts = {}
        for det in detections:
            name = det['class_name']
            object_counts[name] = object_counts.get(name, 0) + 1
        
        # Calculate frame dimensions
        height, width = frame.shape[:2]
        
        # Determine regions (left, center, right, top, bottom)
        regions = {'left': [], 'center': [], 'right': [], 'top': [], 'bottom': []}
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            center_x = (x1 + x2) / 2
            center_y = (y1 + y2) / 2
            
            # Horizontal position
            if center_x < width * 0.33:
                regions['left'].append(det['class_name'])
            elif center_x > width * 0.66:
                regions['right'].append(det['class_name'])
            else:
                regions['center'].append(det['class_name'])
            
            # Vertical position
            if center_y < height * 0.33:
                regions['top'].append(det['class_name'])
            elif center_y > height * 0.66:
                regions['bottom'].append(det['class_name'])
        
        return {
            'detections': detections,
            'summary': summary,
            'object_counts': object_counts,
            'object_list': list(object_counts.keys()),
            'total_objects': len(detections),
            'regions': regions,
            'frame_size': (width, height)
        }
    
    def draw_detections(self, frame: np.ndarray, detections: List[Dict]) -> np.ndarray:
        """Draw bounding boxes and labels on frame"""
        annotated_frame = frame.copy()
        
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            class_name = detection['class_name']
            
            # Get color based on class
            color = self.colors[detection['class_id'] % len(self.colors)]
            
            # Draw bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # Prepare label
            label = f"{class_name}: {confidence:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            
            # Draw label background
            cv2.rectangle(
                annotated_frame, 
                (x1, y1 - label_size[1] - 10), 
                (x1 + label_size[0], y1), 
                color, 
                -1
            )
            
            # Draw label text
            cv2.putText(
                annotated_frame, 
                label, 
                (x1, y1 - 5), 
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.5, 
                (255, 255, 255), 
                2
            )
        
        return annotated_frame
    
    def detect_specific_region(self, frame: np.ndarray, region: str = "center") -> Tuple[List[Dict], str]:
        """
        Detect objects in a specific region (center, left, right, top, bottom)
        Useful for "what's on my hand" type queries
        """
        detections, summary = self.detect_objects(frame)
        
        if not detections:
            return [], "No objects detected"
        
        height, width = frame.shape[:2]
        
        # Filter detections by region
        filtered_detections = []
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            center_x = (x1 + x2) / 2
            center_y = (y1 + y2) / 2
            
            in_region = False
            
            if region == "center":
                in_region = (width * 0.25 <= center_x <= width * 0.75 and 
                           height * 0.25 <= center_y <= height * 0.75)
            elif region == "left":
                in_region = center_x < width * 0.4
            elif region == "right":
                in_region = center_x > width * 0.6
            elif region == "top":
                in_region = center_y < height * 0.4
            elif region == "bottom":
                in_region = center_y > height * 0.6
            
            if in_region:
                filtered_detections.append(det)
        
        # Generate region-specific summary
        if filtered_detections:
            object_counts = {}
            for det in filtered_detections:
                name = det['class_name']
                object_counts[name] = object_counts.get(name, 0) + 1
            
            parts = []
            for obj, count in object_counts.items():
                if count == 1:
                    parts.append(f"a {obj}")
                else:
                    parts.append(f"{count} {obj}s")
            
            region_summary = f"In the {region}, I see {', '.join(parts)}"
        else:
            region_summary = f"No objects detected in the {region}"
        
        return filtered_detections, region_summary


class GroqAIEnhancer:
    """
    AI Enhancement layer using Groq API
    Refines YOLO detections into natural, conversational descriptions
    """
    
    def __init__(self, groq_api_key: Optional[str] = None, model: str = "llama-3.1-8b-instant"):
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "")
        self.model = model
        self.groq_available = bool(self.groq_api_key)
        
        if self.groq_available:
            print("AI Enhancement (Groq) initialized")
        else:
            print("AI Enhancement not available - no Groq API key")
    
    def _call_groq(self, prompt: str) -> str:
        """Make API call to Groq"""
        if not self.groq_available:
            return ""
        
        try:
            url = "https://api.groq.com/openai/v1/chat/completions"
            
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "You are a helpful AI assistant that describes what you see. Be conversational, natural, and concise."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 150
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                return data['choices'][0]['message']['content'].strip()
            else:
                print(f"Groq API error: {response.status_code}")
                return ""
                
        except Exception as e:
            print(f"Groq API error: {e}")
            return ""
    
    def enhance_detection(self, detection_data: Dict, user_query: str = "") -> str:
        """
        Enhance YOLO detection with Groq AI context and refinement
        """
        if not self.groq_available:
            return detection_data['summary']
        
        try:
            # Build context from YOLO detection
            objects = detection_data.get('object_list', [])
            counts = detection_data.get('object_counts', {})
            regions = detection_data.get('regions', {})
            total = detection_data.get('total_objects', 0)
            
            if total == 0:
                return "मुझे इस छवि में कोई वस्तु नहीं दिख रही है।"
            
            # Create detailed context
            object_list_str = ", ".join([f"{count} {name}{'s' if count > 1 else ''}" for name, count in counts.items()])
            
            # Add spatial information
            spatial_info = []
            for region, items in regions.items():
                if items:
                    unique_items = list(set(items))
                    spatial_info.append(f"{region}: {', '.join(unique_items)}")
            
            # Build prompt based on user query
            if user_query:
                prompt = f"""The user asked: "{user_query}"

Based on object detection data, I can see: {object_list_str}.
Spatial layout: {'; '.join(spatial_info) if spatial_info else 'not specified'}

CRITICAL: Respond in Hindi language only. Provide a helpful, conversational response describing what I see. Be specific about the objects and their locations. Keep it natural and concise (2-3 sentences in Hindi). Directly answer the user's question in Hindi."""
            else:
                prompt = f"""Based on object detection data, I can see: {object_list_str}.
Spatial layout: {'; '.join(spatial_info) if spatial_info else 'not specified'}

CRITICAL: Respond in Hindi language only. Describe what I see in a natural, conversational way in Hindi. Mention the main objects and their arrangement. Be concise (2-3 sentences in Hindi)."""
            
            # Call Groq for enhancement
            enhanced_description = self._call_groq(prompt)
            
            if enhanced_description:
                print(f"[Groq Enhancement] {enhanced_description[:100]}...")
                return enhanced_description
            else:
                return detection_data['summary']
            
        except Exception as e:
            print(f"AI enhancement error: {e}")
            return detection_data['summary']
    
    def refine_region_detection(self, region: str, detections: List[Dict], user_query: str = "") -> str:
        """
        Refine detection for a specific region
        """
        if not self.groq_available or not detections:
            return f"{region} क्षेत्र में कोई वस्तु नहीं दिख रही है।"
        
        try:
            # Build object list
            object_counts = {}
            for det in detections:
                name = det['class_name']
                object_counts[name] = object_counts.get(name, 0) + 1
            
            object_list_str = ", ".join([f"{count} {name}{'s' if count > 1 else ''}" for name, count in object_counts.items()])
            
            prompt = f"""The user asked: "{user_query}" (focusing on the {region} area)

I detected: {object_list_str} in the {region} region.

CRITICAL: Respond in Hindi language only. Provide a helpful, conversational response in Hindi. Be specific and answer the user's question directly. Keep it concise (1-2 sentences in Hindi)."""
            
            refined = self._call_groq(prompt)
            
            if refined:
                return refined
            else:
                return f"{region} में मुझे {object_list_str} दिख रहे हैं।"
                
        except Exception as e:
            print(f"Region refinement error: {e}")
            return f"{region} में मुझे {len(detections)} वस्तुएं दिख रही हैं।"


# Global instances
yolo_detector = YOLOv8Detector()

# Initialize AI enhancer - will get API key from assistant or environment
def get_groq_api_key():
    """Try to get Groq API key from various sources"""
    # First try environment variable
    api_key = os.getenv("GROQ_API_KEY", "")
    
    # Then try to import from assistant
    if not api_key:
        try:
            import sys
            if 'assistant' in sys.modules:
                from assistant import GROQ_API_KEY
                api_key = GROQ_API_KEY
        except:
            pass
    
    return api_key

ai_enhancer = GroqAIEnhancer(groq_api_key=get_groq_api_key())


def initialize_vision_system():
    """Initialize both YOLO detector and AI enhancer"""
    success = yolo_detector.load_model()
    
    if success:
        print("\n" + "="*50)
        print("Vision System Initialized!")
        print("="*50)
        print("- YOLOv8n (Nano) detector: Ready")
        print(f"- Groq AI Enhancement: {'Ready' if ai_enhancer.groq_available else 'Not available (add GROQ_API_KEY)'}")
        print("="*50 + "\n")
    else:
        print("Failed to initialize vision system")
    
    return success


def detect_and_enhance(frame: np.ndarray, user_query: str = "", use_ai: bool = True) -> Dict:
    """
    Complete pipeline: Detect objects with YOLOv8n, then enhance with Groq AI
    
    Returns dict with:
        - raw_detections: List of detection dicts
        - yolo_summary: Basic YOLO summary
        - enhanced_description: AI-enhanced description
        - final_response: Best response to speak to user
        - annotated_frame: Frame with bounding boxes drawn
    """
    # Ensure model is loaded
    if not yolo_detector.is_loaded:
        yolo_detector.load_model()
    
    # Get detection data
    detection_data = yolo_detector.get_detection_data(frame)
    
    # Draw detections on frame
    annotated_frame = yolo_detector.draw_detections(frame, detection_data['detections'])
    
    # Get AI enhancement if available and requested
    enhanced_description = None
    if use_ai and ai_enhancer.groq_available:
        enhanced_description = ai_enhancer.enhance_detection(detection_data, user_query)
        final_response = enhanced_description
    else:
        final_response = detection_data['summary']
    
    return {
        'raw_detections': detection_data['detections'],
        'yolo_summary': detection_data['summary'],
        'object_counts': detection_data['object_counts'],
        'enhanced_description': enhanced_description,
        'final_response': final_response,
        'annotated_frame': annotated_frame,
        'total_objects': detection_data['total_objects']
    }


def detect_region(frame: np.ndarray, region: str = "center", user_query: str = "") -> Dict:
    """
    Detect objects in a specific region with optional AI enhancement
    """
    if not yolo_detector.is_loaded:
        yolo_detector.load_model()
    
    detections, region_summary = yolo_detector.detect_specific_region(frame, region)
    annotated_frame = yolo_detector.draw_detections(frame, detections)
    
    # Try AI enhancement for region
    enhanced = None
    if ai_enhancer.groq_available and detections:
        enhanced = ai_enhancer.refine_region_detection(region, detections, user_query)
        final_response = enhanced
    else:
        final_response = region_summary
    
    return {
        'raw_detections': detections,
        'region_summary': region_summary,
        'enhanced_description': enhanced,
        'final_response': final_response,
        'annotated_frame': annotated_frame,
        'region': region
    }


if __name__ == "__main__":
    # Test the vision system
    print("Testing YOLOv8n Vision System with Groq Enhancement...")
    print("Make sure you have GROQ_API_KEY set for AI enhancement\n")
    
    if initialize_vision_system():
        # Open camera
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            print("Cannot open camera")
        else:
            print("Camera opened. Press 'q' to quit, 'd' to detect, 'h' for hand detection")
            print("Commands:")
            print("  'd' - Full scene detection")
            print("  'h' - Hand/center region detection")
            print("  'q' - Quit")
            print()
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Show live feed
                cv2.imshow("IRIS Vision - Press 'd' to detect, 'q' to quit", frame)
                
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q'):
                    break
                elif key == ord('d'):
                    # Full detection
                    print("\n" + "="*50)
                    print("Analyzing full frame...")
                    result = detect_and_enhance(frame, use_ai=True)
                    print(f"YOLO Raw: {result['yolo_summary']}")
                    if result['enhanced_description']:
                        print(f"Groq AI: {result['enhanced_description']}")
                    print(f"Final Response: {result['final_response']}")
                    print("="*50)
                    
                    # Show annotated frame
                    cv2.imshow("Detection Result", result['annotated_frame'])
                    
                elif key == ord('h'):
                    # Hand/center detection
                    print("\n" + "="*50)
                    print("Analyzing center region (hand area)...")
                    result = detect_region(frame, region="center", user_query="What is on my hand?")
                    print(f"Detection: {result['region_summary']}")
                    if result['enhanced_description']:
                        print(f"Groq AI: {result['enhanced_description']}")
                    print(f"Final Response: {result['final_response']}")
                    print("="*50)
                    
                    cv2.imshow("Hand Detection", result['annotated_frame'])
            
            cap.release()
            cv2.destroyAllWindows()
            print("\nVision test complete!")
    else:
        print("Failed to initialize vision system")
