import cv2
import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal
from collections import defaultdict, deque
import time

class SimpleObjectDetector(QObject):
    """Enhanced OpenCV-based object detector with tracking"""
    
    detection_ready = pyqtSignal(list, str)  # detected_objects, summary_text
    
    def __init__(self):
        super().__init__()
        self.face_cascade = None
        self.bg_subtractor = None
        self.confidence_threshold = 0.5
        self.is_loaded = False
        self.detection_colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
            (255, 0, 255), (0, 255, 255), (128, 0, 0), (0, 128, 0),
            (0, 0, 128), (128, 128, 0), (128, 0, 128), (0, 128, 128)
        ]
        
        # Tracking variables
        self.tracked_objects = {}  # {track_id: {'bbox':, 'class':, 'confidence':, 'last_seen':, 'history':}}
        self.next_track_id = 0
        self.max_history = 10
        self.detection_stability = 3  # Number of consecutive detections to confirm
        self.max_lost_frames = 10  # Frames before removing lost track
        
        # Cache for current detections
        self.current_detections_cache = []
        
    def load_model(self):
        """Load OpenCV detection models"""
        try:
            print("Loading OpenCV detection models...")
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(detectShadows=True, varThreshold=50, history=500)
            
            # Load additional classifiers for better object detection
            self.profile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
            self.eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')
            
            self.is_loaded = True
            print("OpenCV detection models loaded successfully")
            return True
            
        except Exception as e:
            print(f"Error loading OpenCV models: {e}")
            return False
    
    def detect_objects(self, frame):
        """Enhanced object detection focusing on persons and specific objects"""
        if not self.is_loaded:
            return [], "Detection not loaded"
        
        try:
            current_detections = []
            detected_objects = []
            
            # Face detection with multiple cascades (high priority)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Frontal faces - optimized parameters
            faces = self.face_cascade.detectMultiScale(
                gray, 
                scaleFactor=1.05,    # Smaller scale factor for better detection
                minNeighbors=4,      # More neighbors for quality
                minSize=(25, 25)     # Reasonable minimum size
            )
            for (x, y, w, h) in faces:
                current_detections.append({
                    'bbox': (x, y, x + w, y + h),
                    'confidence': 0.90,  # High confidence for faces
                    'class_id': 0,
                    'class_name': 'human',
                    'category': 'human',
                    'track_id': None
                })
                detected_objects.append('human')
            
            # Profile faces (side view)
            profiles = self.profile_cascade.detectMultiScale(
                gray, 
                scaleFactor=1.05,
                minNeighbors=4,
                minSize=(25, 25)
            )
            for (x, y, w, h) in profiles:
                # Check if this face is already detected
                if not self._is_overlapping_with_existing((x, y, x + w, y + h), current_detections):
                    current_detections.append({
                        'bbox': (x, y, x + w, y + h),
                        'confidence': 0.85,
                        'class_id': 0,
                        'class_name': 'human',
                        'category': 'human',
                        'track_id': None
                    })
                    detected_objects.append('human')
            
            # Eye detection for face confirmation
            eyes = self.eye_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(15, 15)
            )
            # Boost confidence of nearby face detections
            for (ex, ey, ew, eh) in eyes:
                for detection in current_detections:
                    if detection['class_name'] == 'person':
                        fx1, fy1, fx2, fy2 = detection['bbox']
                        # Check if eye is near the face
                        if (fx1 <= ex <= fx2 and fy1 <= ey <= fy2) or \
                           (abs(ex - fx1) < 40 and abs(ey - fy1) < 40):
                            detection['confidence'] = min(0.98, detection['confidence'] + 0.05)
                            detection['category'] = 'human_face'
            
            # Specific object detection (focused categories)
            self._detect_specific_objects(frame, gray, current_detections, detected_objects)
            
            # Update tracking with focused approach
            self._update_tracking_focused(current_detections)
            
            # Generate clean summary with categories
            summary = self._generate_category_summary()
            
            # Return consolidated detections
            consolidated_detections = self._consolidate_detections(current_detections)
            
            return consolidated_detections, summary
            
        except Exception as e:
            print(f"Detection error: {e}")
            return [], "Detection error"
    
    def _detect_specific_objects(self, frame, gray, current_detections, detected_objects):
        """Detect specific object categories: phones and other common objects"""
        # Detect phones by shape
        self._detect_phones_by_shape(frame, gray, current_detections, detected_objects)
        
        # Detect other common objects by contour analysis
        self._detect_common_objects(frame, gray, current_detections, detected_objects)
    
    def _detect_phones_by_shape(self, frame, gray, current_detections, detected_objects):
        """Detect phones based on rectangular shape and typical dimensions"""
        # Edge detection for better rectangle finding
        edges = cv2.Canny(gray, 50, 150)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        height, width = frame.shape[:2]
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 2000:  # Minimum area for phone-sized objects
                # Get bounding rectangle
                x, y, w, h = cv2.boundingRect(contour)
                
                # Phone-like dimensions (typically tall and thin or wide and flat)
                aspect_ratio = w / h if h > 0 else 1
                phone_like = (
                    (0.4 <= aspect_ratio <= 0.8 and 3000 <= area <= 15000) or  # Vertical phone
                    (1.2 <= aspect_ratio <= 2.5 and 3000 <= area <= 15000) or  # Horizontal phone
                    (0.5 <= aspect_ratio <= 2.0 and 2000 <= area <= 20000)     # General phone range
                )
                
                # Avoid edges and check if not overlapping
                if (phone_like and 
                    x > 20 and y > 20 and 
                    x + w < width - 20 and y + h < height - 20):
                    
                    bbox = (x, y, x + w, y + h)
                    if not self._is_overlapping_with_existing(bbox, current_detections):
                        # Check if it's near a detected human (likely handheld)
                        near_human = False
                        for det in current_detections:
                            if det['class_name'] == 'human':
                                hx1, hy1, hx2, hy2 = det['bbox']
                                # Check if phone is near the human detection
                                if (abs(x - hx1) < 100 and abs(y - hy1) < 150):
                                    near_human = True
                                    break
                        
                        phone_type = "handheld_phone" if near_human else "phone"
                        
                        current_detections.append({
                            'bbox': bbox,
                            'confidence': 0.80 if near_human else 0.65,
                            'class_id': 2,
                            'class_name': 'phone',
                            'category': phone_type,
                            'color': 'device',
                            'track_id': None
                        })
                        detected_objects.append(phone_type)
    
    def _detect_common_objects(self, frame, gray, current_detections, detected_objects):
        """Detect common objects like books, bottles, cups, boxes by shape and color"""
        # Blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Use adaptive thresholding for better object separation
        thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                       cv2.THRESH_BINARY_INV, 11, 2)
        
        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        height, width = frame.shape[:2]
        
        for contour in contours:
            area = cv2.contourArea(contour)
            # Filter by size - detect medium to large objects
            if 1000 < area < 50000:
                x, y, w, h = cv2.boundingRect(contour)
                
                # Avoid edges of frame
                if x < 10 or y < 10 or x + w > width - 10 or y + h > height - 10:
                    continue
                
                aspect_ratio = w / float(h) if h > 0 else 1
                bbox = (x, y, x + w, y + h)
                
                # Check if overlapping with existing detections
                if self._is_overlapping_with_existing(bbox, current_detections):
                    continue
                
                # Classify object by shape
                object_type = None
                confidence = 0.60
                
                # Book: flat rectangle, wider than tall
                if 1.2 <= aspect_ratio <= 3.0 and area > 3000:
                    object_type = 'book'
                    confidence = 0.70
                # Bottle/Cup: tall and thin
                elif 0.25 <= aspect_ratio <= 0.6 and h > 80:
                    object_type = 'bottle'
                    confidence = 0.65
                # Box: nearly square
                elif 0.7 <= aspect_ratio <= 1.3 and area > 2000:
                    object_type = 'box'
                    confidence = 0.60
                # Generic object: any significant shape
                elif area > 2000 and 0.3 <= aspect_ratio <= 4.0:
                    object_type = 'object'
                    confidence = 0.55
                
                if object_type:
                    current_detections.append({
                        'bbox': bbox,
                        'confidence': confidence,
                        'class_id': 99,
                        'class_name': object_type,
                        'category': object_type,
                        'track_id': None
                    })
                    detected_objects.append(object_type)
    
    def _update_tracking_focused(self, current_detections):
        """Focused tracking for persons and specific objects only"""
        current_time = time.time()
        
        # Mark all tracks as not seen this frame
        for track_id in self.tracked_objects:
            self.tracked_objects[track_id]['seen_this_frame'] = False
        
        # Match detections with existing tracks
        for detection in current_detections:
            best_match_id = None
            best_iou = 0
            
            for track_id, track in self.tracked_objects.items():
                # Only match same categories
                if track['category'] != detection.get('category', detection['class_name']):
                    continue
                    
                iou = self._calculate_iou(detection['bbox'], track['bbox'])
                if iou > best_iou and iou > 0.3:  # Reasonable overlap threshold
                    best_iou = iou
                    best_match_id = track_id
            
            if best_match_id is not None:
                # Update existing track
                track = self.tracked_objects[best_match_id]
                track['bbox'] = self._smooth_bbox(track['bbox'], detection['bbox'], track['history'])
                track['confidence'] = max(track['confidence'], detection['confidence'])
                track['class_name'] = detection['class_name']
                track['category'] = detection.get('category', detection['class_name'])
                track['last_seen'] = current_time
                track['seen_this_frame'] = True
                track['consecutive_frames'] = track.get('consecutive_frames', 0) + 1
                
                track['history'].append(detection['bbox'])
                if len(track['history']) > self.max_history:
                    track['history'].popleft()
                    
                detection['track_id'] = best_match_id
            else:
                # Create new track
                new_id = self.next_track_id
                self.next_track_id += 1
                
                self.tracked_objects[new_id] = {
                    'bbox': detection['bbox'],
                    'confidence': detection['confidence'],
                    'class_id': detection['class_id'],
                    'class_name': detection['class_name'],
                    'category': detection.get('category', detection['class_name']),
                    'track_id': new_id,
                    'last_seen': current_time,
                    'seen_this_frame': True,
                    'consecutive_frames': 1,
                    'history': deque([detection['bbox']], maxlen=self.max_history)
                }
                detection['track_id'] = new_id
        
        # Remove old tracks more aggressively
        tracks_to_remove = []
        for track_id, track in self.tracked_objects.items():
            if not track['seen_this_frame']:
                frames_lost = current_time - track['last_seen']
                if frames_lost > self.max_lost_frames:  # Standard timeout
                    tracks_to_remove.append(track_id)
        
        for track_id in tracks_to_remove:
            del self.tracked_objects[track_id]
    
    def _consolidate_detections(self, current_detections):
        """Remove duplicates and consolidate overlapping detections"""
        # Combine current detections with tracked objects
        all_detections = current_detections + list(self.tracked_objects.values())
        
        # Group by category and remove duplicates
        consolidated = {}
        for det in all_detections:
            category = det.get('category', det['class_name'])
            key = f"{category}_{det['bbox']}"
            
            if category not in consolidated or det['confidence'] > consolidated[category]['confidence']:
                consolidated[category] = det
        
        return list(consolidated.values())
    
    def _generate_category_summary(self):
        """Generate summary for all detected objects"""
        if not self.tracked_objects and not self.current_detections_cache:
            return "No objects detected"
        
        # Count all object types
        object_counts = {}
        
        # Process tracked objects
        for track in self.tracked_objects.values():
            if track.get('consecutive_frames', 0) >= 1:  # Include new detections
                category = track.get('category', track['class_name'])
                object_counts[category] = object_counts.get(category, 0) + 1
        
        # Process current detections
        for det in self.current_detections_cache:
            category = det.get('category', det['class_name'])
            object_counts[category] = object_counts.get(category, 0) + 1
        
        if not object_counts:
            return "Scanning for objects..."
        
        # Build summary parts
        parts = []
        for obj_name, count in object_counts.items():
            # Clean up the name
            clean_name = obj_name.lower().replace('_', ' ')
            if count == 1:
                # Use 'a' or 'an' appropriately
                article = 'an' if clean_name[0] in 'aeiou' else 'a'
                parts.append(f"{article} {clean_name}")
            else:
                parts.append(f"{count} {clean_name}s")
        
        return f"I see {', '.join(parts)}"
    
    def _is_overlapping_with_existing(self, bbox, detections):
        """Check if bbox overlaps with existing detections"""
        for det in detections:
            if self._calculate_iou(bbox, det['bbox']) > 0.3:
                return True
        return False
    
    def _calculate_iou(self, box1, box2):
        """Calculate Intersection over Union for two boxes"""
        x1_max = max(box1[0], box2[0])
        y1_max = max(box1[1], box2[1])
        x2_min = min(box1[2], box2[2])
        y2_min = min(box1[3], box2[3])
        
        if x2_min <= x1_max or y2_min <= y1_max:
            return 0
        
        intersection = (x2_min - x1_max) * (y2_min - y1_max)
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0
    
    def _update_tracking_enhanced(self, current_detections):
        """Update object tracks with more lenient criteria"""
        current_time = time.time()
        
        # Mark all tracks as not seen this frame
        for track_id in self.tracked_objects:
            self.tracked_objects[track_id]['seen_this_frame'] = False
        
        # Try to match current detections with existing tracks
        for detection in current_detections:
            best_match_id = None
            best_iou = 0
            
            for track_id, track in self.tracked_objects.items():
                iou = self._calculate_iou(detection['bbox'], track['bbox'])
                if iou > best_iou and iou > 0.2:  # Lower IoU threshold for matching
                    best_iou = iou
                    best_match_id = track_id
            
            if best_match_id is not None:
                # Update existing track
                track = self.tracked_objects[best_match_id]
                track['bbox'] = self._smooth_bbox(track['bbox'], detection['bbox'], track['history'])
                track['confidence'] = max(track['confidence'], detection['confidence'])  # Take higher confidence
                track['class_name'] = detection['class_name']
                track['last_seen'] = current_time
                track['seen_this_frame'] = True
                track['consecutive_frames'] = track.get('consecutive_frames', 0) + 1
                
                # Add to history
                track['history'].append(detection['bbox'])
                if len(track['history']) > self.max_history:
                    track['history'].popleft()
                    
                detection['track_id'] = best_match_id
            else:
                # Create new track with lower stability requirement
                new_id = self.next_track_id
                self.next_track_id += 1
                
                self.tracked_objects[new_id] = {
                    'bbox': detection['bbox'],
                    'confidence': detection['confidence'],
                    'class_id': detection['class_id'],
                    'class_name': detection['class_name'],
                    'track_id': new_id,
                    'last_seen': current_time,
                    'seen_this_frame': True,
                    'consecutive_frames': 1,
                    'history': deque([detection['bbox']], maxlen=self.max_history)
                }
                detection['track_id'] = new_id
        
        # Remove old tracks (more forgiving)
        tracks_to_remove = []
        for track_id, track in self.tracked_objects.items():
            if not track['seen_this_frame']:
                frames_lost = current_time - track['last_seen']
                if frames_lost > self.max_lost_frames * 2:  # Double the tolerance
                    tracks_to_remove.append(track_id)
        
        for track_id in tracks_to_remove:
            del self.tracked_objects[track_id]
    
    def _generate_summary_immediate(self, current_detections):
        """Generate summary including immediate detections"""
        if not current_detections and not self.tracked_objects:
            return "No objects detected"
        
        # Count current detections
        current_counts = {}
        for det in current_detections:
            current_counts[det['class_name']] = current_counts.get(det['class_name'], 0) + 1
        
        # Count tracked objects
        tracked_counts = {}
        for track in self.tracked_objects.values():
            if track['consecutive_frames'] >= 1:  # Even unstable tracks
                tracked_counts[track['class_name']] = tracked_counts.get(track['class_name'], 0) + 1
        
        # Combine counts
        total_counts = {}
        all_classes = set(list(current_counts.keys()) + list(tracked_counts.keys()))
        for cls in all_classes:
            total_counts[cls] = current_counts.get(cls, 0) + tracked_counts.get(cls, 0)
        
        if not total_counts:
            return "Scanning for objects..."
        
        parts = []
        for obj_name, count in total_counts.items():
            if count == 1:
                parts.append(f"a {obj_name}")
            else:
                parts.append(f"{count} {obj_name}s")
        
        return f"I see {', '.join(parts)}"
    
    def _smooth_bbox(self, old_bbox, new_bbox, history):
        """Smooth bounding box using history"""
        if len(history) < 2:
            return new_bbox
        
        # Simple weighted average
        weight_new = 0.7
        weight_old = 0.3
        
        x1 = int(weight_new * new_bbox[0] + weight_old * old_bbox[0])
        y1 = int(weight_new * new_bbox[1] + weight_old * old_bbox[1])
        x2 = int(weight_new * new_bbox[2] + weight_old * old_bbox[2])
        y2 = int(weight_new * new_bbox[3] + weight_old * old_bbox[3])
        
        return (x1, y1, x2, y2)
    
    def _generate_summary(self):
        """Generate summary of tracked objects (backward compatibility)"""
        if not self.tracked_objects:
            return "No objects detected"
        
        object_counts = defaultdict(int)
        for track in self.tracked_objects.values():
            if track['consecutive_frames'] >= 1:  # Show even new detections
                object_counts[track['class_name']] += 1
        
        if not object_counts:
            return "Detecting objects..."
        
        parts = []
        for obj_name, count in object_counts.items():
            if count == 1:
                parts.append(f"a {obj_name}")
            else:
                parts.append(f"{count} {obj_name}s")
        
        return f"I see {', '.join(parts)}"
    
    def draw_detections(self, frame, detections):
        """Draw bounding boxes and labels with category information"""
        annotated_frame = frame.copy()
        
        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            class_name = detection['class_name']
            category = detection.get('category', class_name)
            track_id = detection.get('track_id')
            color_name = detection.get('color', '')
            
            # Choose color based on category
            if 'human' in category.lower() or 'person' in category.lower():
                color = (0, 255, 0)  # Green for humans
            elif 'phone' in category.lower():
                color = (255, 255, 0)  # Yellow for phones
            elif 'red' in category.lower():
                color = (0, 0, 255)  # Red
            elif 'blue' in category.lower():
                color = (255, 0, 0)  # Blue
            elif 'green' in category.lower():
                color = (0, 255, 0)  # Green
            elif 'yellow' in category.lower():
                color = (0, 255, 255)  # Yellow
            else:
                # Choose color based on track ID for consistency
                if track_id is not None:
                    color = self.detection_colors[track_id % len(self.detection_colors)]
                else:
                    color = (0, 255, 0)  # Default green
            
            # Draw bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label background
            if track_id is not None:
                label = f"{category} (ID:{track_id}) {confidence:.2f}"
            else:
                label = f"{category} {confidence:.2f}"
            
            # Add color info if available
            if color_name:
                label += f" [{color_name}]"
            
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            cv2.rectangle(annotated_frame, (x1, y1 - label_size[1] - 10), 
                         (x1 + label_size[0], y1), color, -1)
            
            # Draw label text
            cv2.putText(annotated_frame, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            # Draw tracking trail for stable objects
            if track_id is not None and detection.get('consecutive_frames', 0) > 3:
                history = detection.get('history', deque())
                if len(history) > 1:
                    for i in range(len(history) - 1):
                        alpha = i / len(history)
                        trail_color = tuple(int(c * alpha) for c in color)
                        cv2.circle(annotated_frame, 
                                  (int((history[i][0] + history[i][2]) / 2), 
                                   int((history[i][1] + history[i][3]) / 2)), 
                                  2, trail_color, -1)
        
        return annotated_frame
    
    def set_confidence_threshold(self, threshold):
        """Update confidence threshold for detections"""
        self.confidence_threshold = max(0.1, min(1.0, threshold))

# Global detector instance
detector = SimpleObjectDetector()
