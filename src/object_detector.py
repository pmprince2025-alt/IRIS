import cv2
import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal
import threading
import time
import os

class ObjectDetector(QObject):
    """OpenCV DNN-based YOLO detector with OCR capability"""
    
    detection_ready = pyqtSignal(list, str)  # detected_objects, summary_text
    
    def __init__(self):
        super().__init__()
        self.net = None
        self.class_names = []
        self.confidence_threshold = 0.5
        self.is_loaded = False
        self.detection_colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
            (255, 0, 255), (0, 255, 255), (128, 0, 0), (0, 128, 0),
            (0, 0, 128), (128, 128, 0), (128, 0, 128), (0, 128, 128)
        ]
        # OCR availability
        self.ocr_available = False
        self.ocr_text = ""
        
    def load_model(self):
        """Load YOLOv4-tiny model using OpenCV DNN"""
        try:
            print("Loading YOLOv4-tiny model (OpenCV DNN)...")
            
            # Create models directory
            os.makedirs("models", exist_ok=True)
            
            weights_path = "models/yolov4-tiny.weights"
            cfg_path = "models/yolov4-tiny.cfg"
            names_path = "models/coco.names"
            
            # Download model files if not present
            import urllib.request
            
            if not os.path.exists(weights_path):
                print("Downloading YOLOv4-tiny weights (~23MB)...")
                urllib.request.urlretrieve(
                    "https://github.com/AlexeyAB/darknet/releases/download/yolov4/yolov4-tiny.weights",
                    weights_path
                )
                print("Weights downloaded")
            
            if not os.path.exists(cfg_path):
                print("Downloading YOLOv4-tiny config...")
                urllib.request.urlretrieve(
                    "https://raw.githubusercontent.com/AlexeyAB/darknet/master/cfg/yolov4-tiny.cfg",
                    cfg_path
                )
                print("Config downloaded")
            
            if not os.path.exists(names_path):
                print("Downloading class names...")
                urllib.request.urlretrieve(
                    "https://raw.githubusercontent.com/AlexeyAB/darknet/master/data/coco.names",
                    names_path
                )
                print("Class names downloaded")
            
            # Load YOLO network
            self.net = cv2.dnn.readNetFromDarknet(cfg_path, weights_path)
            
            # Use CPU backend
            self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
            self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            
            # Load class names
            with open(names_path, 'r') as f:
                self.class_names = [line.strip() for line in f.readlines()]
            
            # Initialize OCR (pytesseract)
            try:
                import pytesseract
                self.ocr_available = True
                print("OCR (pytesseract) available")
            except ImportError:
                print("OCR not available - pytesseract not installed")
                print("To enable OCR, install: pip install pytesseract")
            
            self.is_loaded = True
            print("YOLOv4-tiny model loaded successfully")
            return True
            
        except Exception as e:
            print(f"Error loading model: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _get_output_layers(self):
        """Get output layer names for YOLO"""
        layer_names = self.net.getLayerNames()
        return [layer_names[i - 1] for i in self.net.getUnconnectedOutLayers()]
    
    def detect_objects(self, frame, include_ocr=True):
        """Detect objects in a frame, optionally including OCR"""
        if not self.is_loaded or self.net is None:
            return [], "Detection not loaded"
        
        try:
            height, width = frame.shape[:2]
            
            # Create blob for inference
            blob = cv2.dnn.blobFromImage(
                frame, 
                1/255.0,
                (416, 416),
                (0, 0, 0),
                swapRB=True,
                crop=False
            )
            
            self.net.setInput(blob)
            outs = self.net.forward(self._get_output_layers())
            
            # Parse detections
            detections = []
            detected_objects = []
            
            conf_threshold = self.confidence_threshold
            nms_threshold = 0.4
            
            boxes = []
            confidences = []
            class_ids = []
            
            for out in outs:
                for detection in out:
                    scores = detection[5:]
                    class_id = np.argmax(scores)
                    confidence = scores[class_id]
                    
                    if confidence > conf_threshold:
                        center_x = int(detection[0] * width)
                        center_y = int(detection[1] * height)
                        w = int(detection[2] * width)
                        h = int(detection[3] * height)
                        
                        x = int(center_x - w / 2)
                        y = int(center_y - h / 2)
                        
                        if w > 10 and h > 10:
                            boxes.append([x, y, w, h])
                            confidences.append(float(confidence))
                            class_ids.append(class_id)
            
            indices = cv2.dnn.NMSBoxes(boxes, confidences, conf_threshold, nms_threshold)
            
            # Handle both tuple and array return types (OpenCV version compatibility)
            if isinstance(indices, tuple):
                indices = indices[0]
            indices = indices.flatten()
            
            for i in indices:
                x, y, w, h = boxes[i]
                confidence = confidences[i]
                class_id = class_ids[i]
                
                class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"object_{class_id}"
                
                x1 = max(0, min(x, width - 1))
                y1 = max(0, min(y, height - 1))
                x2 = max(0, min(x + w, width - 1))
                y2 = max(0, min(y + h, height - 1))
                
                detection = {
                    'bbox': (x1, y1, x2, y2),
                    'confidence': confidence,
                    'class_id': class_id,
                    'class_name': class_name
                }
                detections.append(detection)
                detected_objects.append(class_name)
            
            # Perform OCR if requested
            ocr_text = ""
            if include_ocr and self.ocr_available:
                ocr_text = self._extract_text(frame)
            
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
                
                summary = f"I see {', '.join(summary_parts)}"
                
                if ocr_text:
                    summary += f". Text found: {ocr_text}"
            else:
                summary = "No objects detected"
                if ocr_text:
                    summary = f"I see text: {ocr_text}"
            
            self.ocr_text = ocr_text
            return detections, summary
            
        except Exception as e:
            print(f"Detection error: {e}")
            return [], "Detection error"
    
    def _extract_text(self, frame):
        """Extract text from image using OCR"""
        try:
            import pytesseract
            
            # Preprocess image for better OCR
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Apply thresholding
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Denoise
            denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)
            
            # Extract text
            text = pytesseract.image_to_string(denoised, config='--psm 6')
            
            # Clean up text
            cleaned = ' '.join(text.split())
            cleaned = ''.join(c for c in cleaned if c.isalnum() or c in ' -.,')
            
            if len(cleaned) > 2:
                return cleaned[:100]  # Limit text length
            return ""
            
        except Exception as e:
            print(f"OCR error: {e}")
            return ""
    
    def detect_with_ai_analysis(self, frame):
        """Detect objects and return structured data for AI analysis"""
        if not self.is_loaded:
            return None
        
        try:
            # Get object detections
            detections, summary = self.detect_objects(frame)
            
            # Get OCR text
            ocr_text = ""
            if self.ocr_available:
                ocr_text = self._extract_text(frame)
            
            # Build structured result
            result = {
                'detections': detections,
                'summary': summary,
                'ocr_text': ocr_text,
                'object_list': [d['class_name'] for d in detections],
                'has_text': len(ocr_text) > 0
            }
            
            return result
            
        except Exception as e:
            print(f"AI analysis error: {e}")
            return None
    
    def draw_detections(self, frame, detections):
        """Draw bounding boxes and labels on frame"""
        annotated_frame = frame.copy()
        
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            class_name = detection['class_name']
            
            color = self.detection_colors[i % len(self.detection_colors)]
            
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            label = f"{class_name}: {confidence:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            cv2.rectangle(annotated_frame, (x1, y1 - label_size[1] - 10), 
                         (x1 + label_size[0], y1), color, -1)
            
            cv2.putText(annotated_frame, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        return annotated_frame

# Global detector instance
detector = ObjectDetector()
