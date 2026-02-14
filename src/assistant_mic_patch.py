"""
Patch file to integrate improved microphone handling into assistant.py

This file contains the replacement functions with better error handling,
voice activity detection, and user feedback.

Usage:
1. Review the functions below
2. Replace the corresponding functions in assistant.py
3. Or import these functions: from src.assistant_mic_patch import *
"""

import numpy as np
import sounddevice as sd
import sys
import time
import queue

# Import from mic_fix module
from src.mic_fix import (
    check_microphone_availability,
    calibrate_mic_improved,
    record_audio_improved,
    list_audio_devices
)

def _get_input_device_id_improved(MIC_DEVICE_ID=None):
    """
    Enhanced version of _get_input_device_id with better error handling.
    Returns a valid input device ID or None.
    """
    if MIC_DEVICE_ID is None:
        return None
    
    try:
        # Check if the specified device is a valid input device
        device_info = sd.query_devices(MIC_DEVICE_ID)
        if device_info.get('max_input_channels', 0) > 0:
            return MIC_DEVICE_ID
        else:
            print(f"[Voice] Warning: Device {MIC_DEVICE_ID} is not an input device")
            return None
    except (ValueError, sd.PortAudioError) as e:
        print(f"[Voice] Warning: Cannot use device {MIC_DEVICE_ID}: {e}")
        return None


def _list_input_devices_improved():
    """Enhanced device listing with better formatting."""
    print("\n" + "="*60)
    print("🎤 Available Microphones (Input Devices)")
    print("="*60)
    
    try:
        devices = sd.query_devices()
        input_devices = [d for d in devices if d.get('max_input_channels', 0) > 0]
        
        if not input_devices:
            print("❌ No microphones found!")
            print("   Please connect a microphone to use voice features.")
            print("="*60)
            return
        
        for device in input_devices:
            idx = device['index']
            name = device['name']
            channels = device.get('max_input_channels', 0)
            rate = device.get('default_samplerate', 0)
            
            # Check if default
            try:
                default_idx = sd.default.device[0]
                is_default = " ⭐ DEFAULT" if idx == default_idx else ""
            except:
                is_default = ""
            
            print(f"  [{idx}] {name}{is_default}")
            print(f"       Channels: {channels}, Sample Rate: {rate:.0f} Hz")
        
        print("="*60)
    except Exception as e:
        print(f"❌ Error listing devices: {e}")
        print("="*60)


def test_microphone_improved(duration=5):
    """
    Enhanced microphone test with real-time volume meter and better diagnostics.
    
    Returns:
        bool: True if microphone is working properly, False otherwise
    """
    print("\n" + "="*60)
    print("🎙️  MICROPHONE TEST")
    print("="*60)
    
    # Check availability first
    available, device_info, error = check_microphone_availability()
    if not available:
        print(f"❌ {error}")
        print("\n💡 Troubleshooting:")
        print("   1. Check if microphone is connected")
        print("   2. Check microphone permissions")
        print("   3. Try a different microphone")
        print("="*60)
        return False
    
    print(f"\n✓ Using: {device_info['name']}")
    print(f"  Channels: {device_info.get('max_input_channels', 0)}")
    print(f"  Sample Rate: {device_info.get('default_samplerate', 0):.0f} Hz")
    print(f"\nSpeak into your microphone for {duration} seconds...")
    print("बोलिए और वॉल्यूम देखिए...\n")
    
    SAMPLE_RATE = 16000
    CHANNELS = 1
    test_buffer = []
    errors = []
    
    def test_callback(indata, frames, time_info, status):
        if status:
            errors.append(str(status))
        
        volume = np.abs(indata).mean()
        test_buffer.append(volume)
        
        # Visual volume meter (30 bars)
        bars = min(int(volume * 150), 30)
        bar_str = "█" * bars + "░" * (30 - bars)
        
        # Color-coded status
        if volume < 0.01:
            status_icon = "🔴"
            status_text = "TOO QUIET"
        elif volume < 0.05:
            status_icon = "🟡"
            status_text = "LOW"
        elif volume < 0.15:
            status_icon = "🟢"
            status_text = "GOOD"
        else:
            status_icon = "🔵"
            status_text = "LOUD"
        
        print(f"\r{status_icon} [{bar_str}] {volume:.4f} {status_text}", end="", flush=True)
    
    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype='float32',
            callback=test_callback
        ):
            time.sleep(duration)
    except Exception as e:
        print(f"\n\n❌ Error accessing microphone: {e}")
        print("="*60)
        return False
    
    print("\n")
    
    # Analysis
    if not test_buffer:
        print("❌ No data received from microphone")
        print("="*60)
        return False
    
    buffer_array = np.array(test_buffer)
    avg_vol = np.mean(buffer_array)
    max_vol = np.max(buffer_array)
    min_vol = np.min(buffer_array)
    median_vol = np.median(buffer_array)
    std_vol = np.std(buffer_array)
    
    print("="*60)
    print("📊 TEST RESULTS")
    print("="*60)
    print(f"Average Volume:   {avg_vol:.6f}")
    print(f"Maximum Volume:   {max_vol:.6f}")
    print(f"Minimum Volume:   {min_vol:.6f}")
    print(f"Median Volume:    {median_vol:.6f}")
    print(f"Std Deviation:    {std_vol:.6f}")
    
    if errors:
        print(f"\n⚠️  Errors: {', '.join(set(errors[:3]))}")
    
    # Assessment
    print("\n" + "="*60)
    print("✅ ASSESSMENT")
    print("="*60)
    
    success = True
    
    if max_vol < 0.008:
        print("❌ CRITICAL: Volume too low")
        print("   Solutions:")
        print("   • Speak much louder")
        print("   • Move microphone closer")
        print("   • Increase microphone gain in system settings")
        print("   • Check if microphone is muted")
        success = False
    elif max_vol < 0.03:
        print("⚠️  WARNING: Volume is low")
        print("   Recommendations:")
        print("   • Speak a bit louder")
        print("   • Move closer to microphone")
        print("   • May work but recognition might be unreliable")
        success = True  # Still usable
    elif max_vol > 0.4:
        print("⚠️  WARNING: Volume very loud (may clip)")
        print("   Recommendations:")
        print("   • Speak softer")
        print("   • Move away from microphone")
        print("   • Reduce microphone gain")
        success = True  # Still usable
    else:
        print("✓ EXCELLENT: Microphone working well!")
        print("  Your microphone is properly configured.")
        print("  Volume levels are in optimal range.")
    
    # Recommended threshold
    recommended_threshold = max(0.015, median_vol + (std_vol * 3))
    recommended_threshold = min(recommended_threshold, 0.12)
    
    print(f"\n💡 Recommended threshold: {recommended_threshold:.6f}")
    print(f"   Add this to assistant.py:")
    print(f"   MANUAL_THRESHOLD = {recommended_threshold:.6f}")
    
    print("="*60)
    return success


def listen_improved(GROQ_API_KEY, SAMPLE_RATE=16000, MIC_DEVICE_ID=None, use_fallback=True):
    """
    Enhanced listen function with better error handling and user feedback.
    
    This replaces the listen() function in assistant.py.
    """
    try:
        # Check microphone availability
        available, device_info, error = check_microphone_availability()
        if not available:
            print(f"\n❌ Microphone Error: {error}")
            print("💡 Please check:")
            print("   1. Microphone is connected")
            print("   2. Microphone permissions are granted")
            print("   3. Correct microphone is selected")
            return None
        
        # Record audio with improved function
        print("\n" + "="*50)
        print("[Voice] 🎤 सुन रही हूं... Listening...")
        print("="*50)
        
        device_id = _get_input_device_id_improved(MIC_DEVICE_ID)
        audio_data = record_audio_improved(
            max_duration=10,
            silence_duration=1.5,
            min_speech_duration=0.5,
            threshold=None,  # Auto-calibrate
            device_id=device_id
        )
        
        if audio_data is None:
            print("[Voice] ❌ No audio captured")
            return None
        
        print("[Voice] 🔄 Processing speech...")
        
        # Transcribe with Groq
        text = transcribe_with_groq_improved(audio_data, GROQ_API_KEY, SAMPLE_RATE)
        
        if text:
            print(f"[Voice] ✓ Recognized: '{text}'")
            return text
        else:
            print("[Voice] ❌ Could not understand speech")
            return None
    
    except KeyboardInterrupt:
        print("\n\n⏹️  Stopped by user")
        return None
    except Exception as e:
        print(f"\n❌ Listen error: {e}")
        import traceback
        traceback.print_exc()
        return None


def transcribe_with_groq_improved(audio_data, GROQ_API_KEY, SAMPLE_RATE=16000):
    """
    Enhanced transcription with better preprocessing and error handling.
    """
    import io
    import wave
    import requests
    
    try:
        # Enhanced audio preprocessing
        max_vol = np.max(np.abs(audio_data))
        if max_vol > 0:
            audio_data = audio_data / max_vol
        
        # Gentle noise reduction
        audio_data = audio_data * 1.1
        audio_data = np.clip(audio_data, -1.0, 1.0)
        
        # Convert to int16
        audio_int16 = (audio_data * 32767).astype(np.int16)
        
        # Create WAV file in memory
        byte_io = io.BytesIO()
        with wave.open(byte_io, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_int16.tobytes())
        
        byte_io.seek(0)
        
        # Call Groq API
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
        
        # Enhanced Hindi prompt for better recognition
        hindi_prompt = """IRIS, Hindi voice assistant. Commands: volume badhao, 
brightness badhao, file banao, message bhejo, whatsapp, google, youtube, band karo."""
        
        files = {
            'file': ('audio.wav', byte_io, 'audio/wav'),
            'model': (None, 'whisper-large-v3-turbo'),
            'response_format': (None, 'json'),
            'language': (None, 'hi'),
            'temperature': (None, '0.0'),
            'prompt': (None, hindi_prompt)
        }
        
        print("[STT] 🌐 Sending to Groq API...")
        response = requests.post(url, headers=headers, files=files, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            text = result.get('text', '').strip()
            
            # Filter hallucinations
            text_lower = text.lower().strip().strip('.').strip(',').strip('।')
            hallucinations = [
                "iris, a professional ai assistant in english",
                "a professional ai assistant",
                "iris ek hindi voice assistant",
                "you", "",
                "thank you", "dhanyavad", "धन्यवाद",
                "ok", "okay", "theek hai", "ठीक है"
            ]
            
            if text_lower in hallucinations or len(text_lower) < 2:
                print(f"[STT] ⚠️  Filtered: '{text}'")
                return None
            
            print(f"[STT] ✓ Transcribed: '{text}'")
            return text
        else:
            print(f"[STT] ❌ API Error: {response.status_code}")
            try:
                error_detail = response.json()
                print(f"[STT] Error details: {error_detail}")
            except:
                pass
            return None
    
    except requests.Timeout:
        print("[STT] ⏰ Timeout - API took too long")
        return None
    except Exception as e:
        print(f"[STT] ❌ Transcription error: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    print("Assistant Microphone Patch Module\n")
    print("This module contains improved microphone functions for assistant.py")
    print("\nTesting microphone...")
    
    success = test_microphone_improved(duration=3)
    
    if success:
        print("\n✅ Microphone is ready for use!")
    else:
        print("\n⚠️  Microphone needs attention")
