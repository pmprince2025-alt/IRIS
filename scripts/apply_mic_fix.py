#!/usr/bin/env python3
"""
Script to apply microphone fixes to assistant.py

This script updates the assistant.py file with improved microphone handling.
It can either apply the fixes directly or create a backup first.

Usage:
    python scripts/apply_mic_fix.py [--backup] [--test-only]
    
Options:
    --backup     Create backup before applying (recommended)
    --test-only  Test imports without applying changes
"""

import sys
import os
import shutil
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_imports():
    """Test if required modules can be imported."""
    print("Testing imports...")
    try:
        import sounddevice as sd
        print(f"✓ sounddevice {sd.__version__}")
    except ImportError as e:
        print(f"✗ sounddevice not found: {e}")
        return False
    
    try:
        import numpy as np
        print(f"✓ numpy {np.__version__}")
    except ImportError as e:
        print(f"✗ numpy not found: {e}")
        return False
    
    try:
        from src.mic_fix import check_microphone_availability
        print("✓ mic_fix module")
    except ImportError as e:
        print(f"✗ mic_fix module not found: {e}")
        return False
    
    return True


def create_backup(file_path):
    """Create a backup of the file."""
    backup_path = file_path.with_suffix('.py.backup')
    counter = 1
    while backup_path.exists():
        backup_path = file_path.with_suffix(f'.py.backup.{counter}')
        counter += 1
    
    shutil.copy2(file_path, backup_path)
    print(f"✓ Backup created: {backup_path}")
    return backup_path


def apply_microphone_fixes():
    """Apply microphone fixes to assistant.py."""
    assistant_path = project_root / "src" / "assistant.py"
    
    if not assistant_path.exists():
        print(f"✗ assistant.py not found at {assistant_path}")
        return False
    
    print(f"\nApplying fixes to {assistant_path}...")
    
    # Read current content
    with open(assistant_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check if already patched
    if 'from src.mic_fix import' in content:
        print("⚠ File appears to be already patched!")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            return False
    
    # Add import statement after existing imports
    import_line = "\n# Enhanced microphone handling\ntry:\n    from src.mic_fix import check_microphone_availability, list_audio_devices\n    MIC_FIX_AVAILABLE = True\nexcept ImportError:\n    print('[Warning] mic_fix module not available, using basic microphone functions')\n    MIC_FIX_AVAILABLE = False\n"
    
    # Find a good place to insert (after the brains imports)
    insert_marker = "from brains import get_user_data_brain, UserData"
    if insert_marker in content:
        content = content.replace(insert_marker, insert_marker + import_line)
        print("✓ Added mic_fix imports")
    else:
        print("⚠ Could not find import location, adding after sys.path.insert")
        insert_marker = "sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))"
        content = content.replace(insert_marker, insert_marker + import_line)
    
    # Update _list_input_devices function
    old_list_func = '''def _list_input_devices():
    print("\\n--- Available Input Devices ---")
    try:
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        for i, d in enumerate(input_devices):
            print(f"Index {d['index']}: {d['name']}")
        print("-------------------------------")
    except: pass'''
    
    new_list_func = '''def _list_input_devices():
    """List available input devices with better formatting."""
    if MIC_FIX_AVAILABLE:
        try:
            list_audio_devices()
            return
        except:
            pass
    
    # Fallback to basic listing
    print("\\n--- Available Input Devices ---")
    try:
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        if not input_devices:
            print("❌ No microphones found")
        for i, d in enumerate(input_devices):
            print(f"Index {d['index']}: {d['name']}")
        print("-------------------------------")
    except Exception as e:
        print(f"Error: {e}")'''
    
    if old_list_func in content:
        content = content.replace(old_list_func, new_list_func)
        print("✓ Updated _list_input_devices()")
    else:
        print("⚠ Could not update _list_input_devices() - pattern not found")
    
    # Add microphone check to calibrate_mic
    old_calibrate_start = '''def calibrate_mic(duration=1.0):
    """Improved calibration with better noise analysis"""
    print("[Voice] माइक्रोफोन कैलिब्रेट हो रहा है... (1 सेकंड शांत रहें)")
    device_id = _get_input_device_id()
    buffer = []'''
    
    new_calibrate_start = '''def calibrate_mic(duration=1.0):
    """Improved calibration with better noise analysis"""
    # Check microphone availability first
    if MIC_FIX_AVAILABLE:
        try:
            from src.mic_fix import check_microphone_availability
            available, device_info, error = check_microphone_availability()
            if not available:
                print(f"[Voice] ❌ Microphone error: {error}")
                print("[Voice] Using default threshold")
                return 0.025
        except:
            pass
    
    print("[Voice] माइक्रोफोन कैलिब्रेट हो रहा है... (1 सेकंड शांत रहें)")
    device_id = _get_input_device_id()
    buffer = []
    errors = []'''
    
    if old_calibrate_start in content:
        content = content.replace(old_calibrate_start, new_calibrate_start)
        print("✓ Enhanced calibrate_mic()")
    else:
        print("⚠ Could not update calibrate_mic() - pattern not found")
    
    # Update callback to track errors
    old_callback = '''    def callback(indata, frames, time, status):
        buffer.append(np.abs(indata).mean())'''
    
    new_callback = '''    def callback(indata, frames, time, status):
        if status:
            errors.append(str(status))
        buffer.append(np.abs(indata).mean())'''
    
    # Only replace in calibrate_mic function context
    if old_callback in content:
        content = content.replace(old_callback, new_callback, 1)  # Replace first occurrence
        print("✓ Added error tracking to calibration")
    
    # Add error handling to calibration
    old_calibrate_with = '''    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=callback, device=device_id):
        sd.sleep(int(duration * 1000))
        
    if not buffer: 
        return 0.015  # Default threshold if calibration fails'''
    
    new_calibrate_with = '''    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=callback, device=device_id):
            sd.sleep(int(duration * 1000))
    except Exception as e:
        print(f"[Voice] Calibration error: {e}")
        return 0.025  # Safe default
        
    if not buffer or len(buffer) < 5: 
        print("[Voice] Insufficient calibration data")
        return 0.025  # Default threshold if calibration fails
    
    if errors:
        print(f"[Voice] Calibration warnings: {', '.join(set(errors[:2]))}")'''
    
    if old_calibrate_with in content:
        content = content.replace(old_calibrate_with, new_calibrate_with)
        print("✓ Added try-except to calibration")
    
    # Improve threshold validation in calibrate_mic
    old_threshold_set = '''    # Cap the threshold to reasonable range
    threshold = min(threshold, 0.15)
    
    print(f"[Voice] Threshold Set: {threshold:.6f}")'''
    
    new_threshold_set = '''    # Cap the threshold to reasonable range
    threshold = min(threshold, 0.15)
    
    # Ensure threshold is not too low
    if threshold < 0.012:
        print("[Voice] Threshold too low, adjusting to 0.02")
        threshold = 0.02
    
    print(f"[Voice] Threshold Set: {threshold:.6f}")'''
    
    if old_threshold_set in content:
        content = content.replace(old_threshold_set, new_threshold_set)
        print("✓ Improved threshold validation")
    
    # Write updated content
    with open(assistant_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"\n✓ Successfully applied microphone fixes to {assistant_path}")
    return True


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Apply microphone fixes to assistant.py')
    parser.add_argument('--backup', action='store_true', help='Create backup before applying')
    parser.add_argument('--test-only', action='store_true', help='Test imports only')
    
    args = parser.parse_args()
    
    print("="*60)
    print("IRIS Microphone Fix Installer")
    print("="*60)
    
    # Test imports
    if not test_imports():
        print("\n✗ Import test failed!")
        print("Please ensure all dependencies are installed:")
        print("  pip install sounddevice numpy")
        return 1
    
    if args.test_only:
        print("\n✓ Import test passed!")
        return 0
    
    # Create backup if requested
    assistant_path = project_root / "src" / "assistant.py"
    if args.backup:
        if not assistant_path.exists():
            print(f"\n✗ assistant.py not found at {assistant_path}")
            return 1
        backup_path = create_backup(assistant_path)
        print(f"Backup created: {backup_path}")
    
    # Apply fixes
    if apply_microphone_fixes():
        print("\n" + "="*60)
        print("✅ INSTALLATION COMPLETE")
        print("="*60)
        print("\nNext steps:")
        print("1. Test your microphone:")
        print("   python src/mic_fix.py")
        print("\n2. Run IRIS:")
        print("   python run.py")
        print("\n3. If issues persist, read:")
        print("   docs/MICROPHONE_FIX.md")
        return 0
    else:
        print("\n✗ Installation failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
