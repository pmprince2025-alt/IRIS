#!/usr/bin/env python3
"""
Quick test to verify IRIS can initialize
"""

import sys
import os

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

def test_initialization():
    """Test that all modules can be imported and initialized"""
    print("IRIS Initialization Test")
    print("=" * 50)
    
    tests = []
    
    # Test 1: Import core modules
    try:
        print("\n[1/5] Testing core imports...")
        import assistant
        tests.append(("Assistant Module", True))
        print("  ✓ Assistant module imported")
    except Exception as e:
        tests.append(("Assistant Module", False))
        print(f"  ✗ Error: {e}")
    
    # Test 2: UltraFastTTS
    try:
        print("\n[2/5] Testing UltraFastTTS...")
        from ultra_tts import get_tts
        tts = get_tts()
        tests.append(("UltraFastTTS", True))
        print("  ✓ TTS initialized successfully")
    except Exception as e:
        tests.append(("UltraFastTTS", False))
        print(f"  ✗ Error: {e}")
    
    # Test 3: Search Brain
    try:
        print("\n[3/5] Testing Search Brain...")
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from brains import get_search_brain
        tests.append(("Search Brain", True))
        print("  ✓ Search brain available")
    except Exception as e:
        tests.append(("Search Brain", False))
        print(f"  ✗ Error: {e}")
    
    # Test 4: Check audio
    try:
        print("\n[4/5] Testing audio system...")
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        tests.append(("Audio System", True))
        print("  ✓ Audio system ready")
    except Exception as e:
        tests.append(("Audio System", False))
        print(f"  ✗ Error: {e}")
    
    # Test 5: Check dependencies
    try:
        print("\n[5/5] Testing key dependencies...")
        import numpy
        import sounddevice
        import requests
        tests.append(("Dependencies", True))
        print("  ✓ All key dependencies available")
    except Exception as e:
        tests.append(("Dependencies", False))
        print(f"  ✗ Error: {e}")
    
    # Summary
    print("\n" + "=" * 50)
    print("Test Summary:")
    passed = sum(1 for _, status in tests if status)
    total = len(tests)
    
    for name, status in tests:
        icon = "✓" if status else "✗"
        print(f"  {icon} {name}")
    
    print(f"\nPassed: {passed}/{total}")
    
    if passed == total:
        print("\n🎉 All systems ready! IRIS can run successfully.")
        print("\nTo start IRIS:")
        print("  python run.py")
        return True
    else:
        print("\n⚠️  Some components failed. Check errors above.")
        return False

if __name__ == "__main__":
    try:
        success = test_initialization()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
