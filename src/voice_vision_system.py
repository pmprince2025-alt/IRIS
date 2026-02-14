"""
Voice-Triggered Vision System for IRIS
Integrates YOLOv8n object detection with Groq AI enhancement and voice commands
"""

import cv2
import numpy as np
import threading
import time
import sys
import os
from typing import Optional, Callable, Dict
from dataclasses import dataclass
from enum import Enum

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import our YOLOv8 vision system
from src.yolov8_vision import (
    yolo_detector, 
    ai_enhancer, 
    detect_and_enhance, 
    detect_region,
    initialize_vision_system
)


class VisionCommandType(Enum):
    """Types of vision commands supported"""
    FULL_SCENE = "full_scene"           # "what do you see"
    CENTER_REGION = "center_region"     # "what's on my hand"
    LEFT_REGION = "left_region"         # "what's on the left"
    RIGHT_REGION = "right_region"       # "what's on the right"
    SPECIFIC_OBJECT = "specific_object" # "find the [object]"
    ANALYZE_SCENE = "analyze_scene"     # "analyze this"


@dataclass
class VisionCommand:
    """Represents a vision command from voice input"""
    command_type: VisionCommandType
    query_text: str
    region: Optional[str] = None
    target_object: Optional[str] = None


class VoiceTriggeredVision:
    """
    Main class for voice-triggered vision system
    Captures camera frames when voice commands are detected
    """
    
    def __init__(self):
        self.camera = None
        self.is_camera_active = False
        self.last_frame = None
        self.vision_results = None
        
        # Command keywords for detection (English + Hindi)
        self.command_keywords = {
            VisionCommandType.FULL_SCENE: [
                "what do you see", "what can you see", "describe", 
                "tell me what you see", "what's in front of me",
                "look around", "what is visible",
                # Hindi commands
                "तुम क्या देख रहे हो", "क्या दिख रहा है", "बताओ क्या है",
                "देखो क्या है", "सामने क्या है", "क्या देख रहे हो"
            ],
            VisionCommandType.CENTER_REGION: [
                "what is on my hand", "what's on my hand", "what do i have",
                "what am i holding", "in my hand", "on my hand",
                "what's this", "what is this", "identify this",
                # Hindi commands
                "मेरे हाथ में क्या है", "हाथ में क्या है", "यह क्या है",
                "मैंने क्या पकड़ा है", "पहचानो इसे"
            ],
            VisionCommandType.LEFT_REGION: [
                "what's on the left", "what is on the left", 
                "to my left", "on the left side",
                # Hindi commands
                "बाएं क्या है", "बाएं तरफ क्या है", "बाईं ओर क्या है"
            ],
            VisionCommandType.RIGHT_REGION: [
                "what's on the right", "what is on the right",
                "to my right", "on the right side",
                # Hindi commands
                "दाएं क्या है", "दाएं तरफ क्या है", "दाईं ओर क्या है"
            ],
            VisionCommandType.ANALYZE_SCENE: [
                "analyze this", "analyze the image", "detailed analysis",
                "tell me more", "explain what you see",
                # Hindi commands
                "विस्तार से बताओ", "डिटेल में बताओ", "एनालाइज करो"
            ]
        }
        
    def initialize(self) -> bool:
        """Initialize camera and vision system"""
        print("[Vision System] Initializing...")
        
        # Initialize YOLOv8n detector
        if not initialize_vision_system():
            print("[Vision System] Failed to initialize YOLOv8n")
            return False
        
        # Try to open camera
        self.camera = cv2.VideoCapture(0)
        if not self.camera.isOpened():
            print("[Vision System] Warning: Cannot open camera")
            # Don't fail - camera might be used later
        else:
            self.is_camera_active = True
            print("[Vision System] Camera initialized")
        
        print("[Vision System] Ready!")
        return True
    
    def capture_frame(self) -> Optional[np.ndarray]:
        """Capture a single frame from camera"""
        if not self.camera or not self.is_camera_active:
            # Try to reopen camera
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                return None
            self.is_camera_active = True
        
        ret, frame = self.camera.read()
        if ret:
            self.last_frame = frame
            return frame
        return None
    
    def parse_voice_command(self, text: str) -> Optional[VisionCommand]:
        """
        Parse voice text to determine if it's a vision command
        """
        text_lower = text.lower().strip()
        
        # Check each command type
        for cmd_type, keywords in self.command_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    # Determine region based on command type
                    region = None
                    if cmd_type == VisionCommandType.CENTER_REGION:
                        region = "center"
                    elif cmd_type == VisionCommandType.LEFT_REGION:
                        region = "left"
                    elif cmd_type == VisionCommandType.RIGHT_REGION:
                        region = "right"
                    
                    return VisionCommand(
                        command_type=cmd_type,
                        query_text=text,
                        region=region
                    )
        
        return None
    
    def process_vision_command(self, command: VisionCommand) -> Dict:
        """
        Process a vision command and return results
        """
        print(f"[Vision] Processing command: {command.command_type.value}")
        print(f"[Vision] Query: {command.query_text}")
        
        # Capture frame
        frame = self.capture_frame()
        if frame is None:
            return {
                'success': False,
                'error': 'Cannot access camera',
                'response': 'मुझे कैमरा एक्सेस करने में समस्या हो रही है। कृपया जांचें कि कैमरा कनेक्ट है।'
            }
        
        print("[Vision] Frame captured, analyzing...")
        
        # Process based on command type
        if command.command_type == VisionCommandType.CENTER_REGION:
            # Focus on center region (hand area)
            result = detect_region(
                frame, 
                region="center", 
                user_query=command.query_text
            )
            
        elif command.command_type == VisionCommandType.LEFT_REGION:
            result = detect_region(
                frame,
                region="left",
                user_query=command.query_text
            )
            
        elif command.command_type == VisionCommandType.RIGHT_REGION:
            result = detect_region(
                frame,
                region="right",
                user_query=command.query_text
            )
            
        else:  # FULL_SCENE, ANALYZE_SCENE or default
            # Use full detection with AI enhancement
            use_ai = (command.command_type == VisionCommandType.ANALYZE_SCENE or 
                     ai_enhancer.groq_available)
            result = detect_and_enhance(frame, command.query_text, use_ai=use_ai)
        
        # Store results
        self.vision_results = result
        
        # Build response
        response_data = {
            'success': True,
            'response': result['final_response'],
            'yolo_detection': result.get('yolo_summary') or result.get('region_summary'),
            'ai_enhancement': result.get('enhanced_description'),
            'objects_detected': list(result.get('object_counts', {}).keys()),
            'total_objects': result.get('total_objects', len(result.get('raw_detections', []))),
            'annotated_frame': result['annotated_frame']
        }
        
        print(f"[Vision] Response: {response_data['response'][:100]}...")
        
        return response_data
    
    def quick_detect(self) -> Dict:
        """
        Quick detection without specific command context
        Returns basic detection results
        """
        frame = self.capture_frame()
        if frame is None:
            return {'success': False, 'error': 'No camera'}
        
        result = detect_and_enhance(frame, use_ai=True)
        
        return {
            'success': True,
            'response': result['final_response'],
            'objects': result['object_counts'],
            'frame': result['annotated_frame']
        }
    
    def is_vision_command(self, text: str) -> bool:
        """Check if text is a vision command"""
        return self.parse_voice_command(text) is not None
    
    def handle_voice_input(self, text: str) -> Optional[Dict]:
        """
        Main entry point: handle voice input and return vision results if applicable
        Returns None if not a vision command
        """
        command = self.parse_voice_command(text)
        
        if command is None:
            return None
        
        return self.process_vision_command(command)
    
    def release(self):
        """Release camera resources"""
        if self.camera:
            self.camera.release()
            self.is_camera_active = False
            print("[Vision System] Camera released")
    
    def __del__(self):
        self.release()


# Global instance
vision_system = VoiceTriggeredVision()


def initialize_voice_vision():
    """Initialize the voice-triggered vision system"""
    return vision_system.initialize()


def process_voice_command(text: str) -> Optional[Dict]:
    """
    Process voice command - returns vision results if applicable, None otherwise
    """
    return vision_system.handle_voice_input(text)


def is_vision_query(text: str) -> bool:
    """Check if text is a vision-related query"""
    return vision_system.is_vision_command(text)


# Test function
if __name__ == "__main__":
    print("=" * 50)
    print("Voice-Triggered Vision System Test")
    print("=" * 50)
    
    if initialize_voice_vision():
        print("\nTest commands:")
        print("English:")
        print("- 'what do you see'")
        print("- 'what is on my hand'")
        print("- 'what's on the left'")
        print("- 'analyze this'")
        print("\nHindi:")
        print("- 'तुम क्या देख रहे हो'")
        print("- 'मेरे हाथ में क्या है'")
        print("- 'बाएं क्या है'")
        print("- 'विस्तार से बताओ'")
        print("- 'q' to quit")
        print()
        
        while True:
            try:
                user_input = input("Enter command: ").strip()
                
                if user_input.lower() == 'q':
                    break
                
                if not user_input:
                    continue
                
                # Process command
                result = process_voice_command(user_input)
                
                if result:
                    print(f"\n Vision Result:")
                    print(f"Response: {result['response']}")
                    print(f"YOLO Detection: {result['yolo_detection']}")
                    if result['ai_enhancement']:
                        print(f"AI Enhancement: {result['ai_enhancement']}")
                    print(f"Objects: {result.get('objects_detected', [])}")
                    print(f"Total: {result.get('total_objects', 0)} objects")
                    
                    # Show annotated frame
                    if 'annotated_frame' in result:
                        cv2.imshow("Detection", result['annotated_frame'])
                        cv2.waitKey(1)
                else:
                    print("Not a vision command")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        
        vision_system.release()
        cv2.destroyAllWindows()
        print("\nVision system test complete!")
    else:
        print("Failed to initialize vision system")
