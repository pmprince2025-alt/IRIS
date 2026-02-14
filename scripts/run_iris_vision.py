#!/usr/bin/env python3
"""
IRIS - Voice-Triggered Vision Assistant
Main runner script with YOLOv8n object detection and Groq AI enhancement
"""

import sys
import os

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def check_dependencies():
    """Check if required dependencies are installed"""
    print("Checking dependencies...")
    
    missing = []
    
    try:
        import cv2
        print(" OpenCV (cv2): OK")
    except ImportError:
        missing.append("opencv-python")
        print(" OpenCV (cv2): MISSING")
    
    try:
        import numpy
        print(" NumPy: OK")
    except ImportError:
        missing.append("numpy")
        print(" NumPy: MISSING")
    
    try:
        from ultralytics import YOLO
        print(" Ultralytics (YOLOv8): OK")
    except ImportError:
        missing.append("ultralytics")
        print(" Ultralytics (YOLOv8): MISSING")
    
    try:
        import torch
        print(" PyTorch: OK")
    except ImportError:
        missing.append("torch")
        print(" PyTorch: MISSING")
    
    try:
        import sounddevice
        print(" SoundDevice: OK")
    except ImportError:
        missing.append("sounddevice")
        print(" SoundDevice: MISSING")
    
    try:
        import requests
        print(" Requests: OK")
    except ImportError:
        missing.append("requests")
        print(" Requests: MISSING")
    
    if missing:
        print(f"\n Missing dependencies: {', '.join(missing)}")
        print(" Install with: pip install " + " ".join(missing))
        return False
    
    print("\n All dependencies OK!")
    return True

def main():
    """Main entry point"""
    print("=" * 60)
    print("  IRIS - Voice-Triggered Vision Assistant")
    print("  YOLOv8n + Groq AI Enhancement")
    print("=" * 60)
    print()
    
    # Check dependencies
    if not check_dependencies():
        print("\nPlease install missing dependencies and try again.")
        print("Run: pip install -r requirements.txt")
        sys.exit(1)
    
    print()
    print("Features:")
    print("  - YOLOv8n (Nano) for fast object detection")
    print("  - Groq AI for intelligent description refinement")
    print("  - Voice commands for hands-free operation")
    print()
    print("Vision Commands:")
    print("  'what do you see'          - Analyze full scene")
    print("  'what is on my hand'       - Focus on hand/center")
    print("  'what's on the left'       - Focus on left side")
    print("  'what's on the right'      - Focus on right side")
    print("  'analyze this'             - Detailed analysis")
    print()
    print("Press Ctrl+C to exit")
    print("=" * 60)
    print()
    
    # Import and run the assistant
    try:
        from assistant import run_loop
        run_loop()
    except KeyboardInterrupt:
        print("\n\n Shutting down IRIS...")
        print(" Goodbye!")
    except Exception as e:
        print(f"\n Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
