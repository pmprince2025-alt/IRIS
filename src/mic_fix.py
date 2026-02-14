"""
Microphone Fix Module for IRIS
This module contains improved microphone handling functions with better error handling,
voice activity detection, and fallback mechanisms.
"""

import numpy as np
import sounddevice as sd
import sys
import time
import queue

# Audio settings
SAMPLE_RATE = 16000
CHANNELS = 1

def check_microphone_availability():
    """
    Check if a microphone is available and accessible.
    Returns (available: bool, device_info: dict or None, error_message: str or None)
    """
    try:
        devices = sd.query_devices()
        if not devices:
            return False, None, "No audio devices found"
        
        # Find input devices
        input_devices = [d for d in devices if d.get('max_input_channels', 0) > 0]
        
        if not input_devices:
            return False, None, "No microphone (input device) found"
        
        # Get default input device
        try:
            default_input = sd.query_devices(kind='input')
            return True, default_input, None
        except Exception as e:
            # Try first available input device
            return True, input_devices[0], None
            
    except Exception as e:
        return False, None, f"Error checking microphone: {str(e)}"


def calibrate_mic_improved(duration=1.5, device_id=None):
    """
    Improved calibration with better noise analysis and error handling.
    
    Returns:
        float: Calibrated threshold value, or None if calibration failed
    """
    print("[Voice] माइक्रोफोन कैलिब्रेट हो रहा है... (शांत रहें)")
    print("[Voice] Calibrating microphone... (stay quiet)")
    
    # Check microphone availability first
    available, device_info, error = check_microphone_availability()
    if not available:
        print(f"[Voice] ❌ Microphone not available: {error}")
        return None
    
    buffer = []
    errors = []
    
    def callback(indata, frames, time_info, status):
        if status:
            errors.append(str(status))
        try:
            volume = np.abs(indata).mean()
            buffer.append(volume)
        except Exception as e:
            errors.append(str(e))
    
    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE, 
            channels=CHANNELS, 
            dtype='float32', 
            callback=callback, 
            device=device_id
        ):
            sd.sleep(int(duration * 1000))
    except Exception as e:
        print(f"[Voice] ❌ Calibration failed: {e}")
        print("[Voice] Using default threshold: 0.025")
        return 0.025
    
    # Check for errors during recording
    if errors:
        print(f"[Voice] ⚠️  Errors during calibration: {', '.join(set(errors[:3]))}")
    
    if not buffer or len(buffer) < 10:
        print("[Voice] ⚠️  Insufficient calibration data")
        print("[Voice] Using default threshold: 0.025")
        return 0.025
    
    # Enhanced noise analysis
    buffer_array = np.array(buffer)
    avg_noise = np.mean(buffer_array)
    median_noise = np.median(buffer_array)
    max_noise = np.max(buffer_array)
    std_noise = np.std(buffer_array)
    percentile_95 = np.percentile(buffer_array, 95)
    
    print(f"[Voice] 📊 Noise Analysis:")
    print(f"         Avg: {avg_noise:.6f}, Median: {median_noise:.6f}")
    print(f"         Max: {max_noise:.6f}, Std: {std_noise:.6f}")
    print(f"         95th percentile: {percentile_95:.6f}")
    
    # Intelligent threshold calculation
    # Use median + multiple of std dev, but cap based on percentile
    threshold_candidate1 = median_noise + (std_noise * 3)
    threshold_candidate2 = percentile_95 * 1.5
    
    # Choose the more conservative (higher) threshold
    threshold = max(threshold_candidate1, threshold_candidate2)
    
    # Ensure threshold is within reasonable bounds
    threshold = max(0.015, min(threshold, 0.12))
    
    # Additional check: if environment is very quiet, use minimum threshold
    if median_noise < 0.005:
        threshold = max(threshold, 0.02)
        print("[Voice] 🔇 Very quiet environment detected")
    
    # Check if environment is too noisy
    if median_noise > 0.05:
        print("[Voice] 📢 Noisy environment detected")
        threshold = max(threshold, median_noise * 2)
    
    print(f"[Voice] ✓ Threshold: {threshold:.6f}")
    print(f"[Voice] 💡 Tip: Speak with volume > {threshold:.4f}")
    
    return threshold


def record_audio_improved(
    max_duration=10, 
    silence_duration=1.5, 
    min_speech_duration=0.5,
    threshold=None,
    device_id=None
):
    """
    Improved audio recording with better voice activity detection.
    
    Args:
        max_duration: Maximum recording duration in seconds
        silence_duration: Seconds of silence to stop recording
        min_speech_duration: Minimum speech duration to be valid
        threshold: Voice detection threshold (auto-calibrated if None)
        device_id: Microphone device ID (default if None)
    
    Returns:
        numpy.ndarray: Recorded audio, or None if failed
    """
    # Check microphone first
    available, device_info, error = check_microphone_availability()
    if not available:
        print(f"[Voice] ❌ Cannot record: {error}")
        return None
    
    # Calibrate if threshold not provided
    if threshold is None:
        threshold = calibrate_mic_improved(1.5, device_id)
        if threshold is None:
            print("[Voice] ❌ Calibration failed, cannot record")
            return None
    
    print("\n👂 [Voice] Listening... बोलिए...")
    
    audio_queue_local = queue.Queue()
    recorded_chunks = []
    errors = []
    
    def callback(indata, frames, time_info, status):
        if status:
            errors.append(str(status))
        audio_queue_local.put(indata.copy())
    
    # Voice activity detection state
    speech_started = False
    speech_samples = 0
    silence_samples = 0
    total_samples = 0
    
    max_silence_samples = int(silence_duration * SAMPLE_RATE)
    min_speech_samples = int(min_speech_duration * SAMPLE_RATE)
    max_samples = int(max_duration * SAMPLE_RATE)
    
    # For adaptive threshold
    recent_volumes = []
    max_volume_history = 30
    
    # Visual feedback
    listen_start = time.time()
    last_update = time.time()
    
    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype='float32',
            callback=callback,
            device=device_id
        ):
            while total_samples < max_samples:
                try:
                    # Progress indicator
                    if time.time() - last_update > 0.5:
                        elapsed = time.time() - listen_start
                        status_icon = "🎤" if speech_started else "⏳"
                        print(f"\r{status_icon} [{elapsed:.1f}s]", end="", flush=True)
                        last_update = time.time()
                    
                    # Get audio chunk
                    chunk = audio_queue_local.get(timeout=0.1)
                    volume = np.abs(chunk).mean()
                    
                    # Track recent volumes
                    recent_volumes.append(volume)
                    if len(recent_volumes) > max_volume_history:
                        recent_volumes.pop(0)
                    
                    # Before speech starts
                    if not speech_started:
                        # Need consistent volume above threshold to start
                        if len(recent_volumes) >= 5:
                            recent_avg = np.mean(recent_volumes[-5:])
                            recent_max = np.max(recent_volumes[-5:])
                            
                            # Speech detected if recent average exceeds threshold
                            # AND at least one peak is significantly higher
                            if recent_avg > threshold * 1.3 and recent_max > threshold * 2:
                                speech_started = True
                                print(f"\n🎤 Speech detected! (vol: {volume:.4f})")
                                # Keep some pre-speech audio (last 10 chunks)
                                if len(recorded_chunks) > 10:
                                    recorded_chunks = recorded_chunks[-10:]
                        
                        # Keep rolling buffer
                        recorded_chunks.append(chunk)
                        if len(recorded_chunks) > 15:
                            recorded_chunks.pop(0)
                        
                        # Timeout if no speech after 10 seconds
                        if time.time() - listen_start > 10:
                            print("\n⏰ Timeout - no speech detected")
                            return None
                        
                        continue
                    
                    # Recording speech
                    recorded_chunks.append(chunk)
                    total_samples += len(chunk)
                    speech_samples += len(chunk)
                    
                    # Silence detection - use adaptive threshold
                    adaptive_threshold = threshold * 0.7
                    if volume < adaptive_threshold:
                        silence_samples += len(chunk)
                        
                        # Stop if enough silence after enough speech
                        if silence_samples >= max_silence_samples:
                            if speech_samples >= min_speech_samples:
                                print("\n✓ Recording complete")
                                break
                            else:
                                # False trigger - too short
                                duration_sec = speech_samples / SAMPLE_RATE
                                print(f"\n⚠️  Too short ({duration_sec:.1f}s), listening again...")
                                speech_started = False
                                recorded_chunks = recorded_chunks[-10:]
                                speech_samples = 0
                                silence_samples = 0
                                listen_start = time.time()
                    else:
                        # Reset silence counter on speech
                        silence_samples = 0
                
                except queue.Empty:
                    # Check for timeout during recording
                    if speech_started and time.time() - listen_start > max_duration + 5:
                        print("\n⏰ Maximum duration reached")
                        break
                    continue
    
    except Exception as e:
        print(f"\n❌ Recording error: {e}")
        return None
    
    print()  # Newline after progress
    
    # Check for errors
    if errors:
        print(f"[Voice] ⚠️  Recording errors: {', '.join(set(errors[:3]))}")
    
    # Validate recording
    if not recorded_chunks:
        print("[Voice] ❌ No audio recorded")
        return None
    
    if not speech_started:
        print("[Voice] ❌ No speech detected")
        return None
    
    # Combine chunks
    try:
        full_audio = np.concatenate(recorded_chunks)
    except Exception as e:
        print(f"[Voice] ❌ Error combining audio: {e}")
        return None
    
    # Analyze recording
    duration = len(full_audio) / SAMPLE_RATE
    max_amp = np.max(np.abs(full_audio))
    avg_amp = np.mean(np.abs(full_audio))
    
    print(f"[Voice] 📊 Recorded: {duration:.2f}s")
    print(f"         Max: {max_amp:.4f}, Avg: {avg_amp:.4f}")
    
    # Quality checks
    if max_amp < 0.008:
        print("[Voice] ⚠️  Very quiet recording - please speak louder")
        return None
    
    if duration < 0.25:
        print("[Voice] ⚠️  Recording too short")
        return None
    
    if duration > max_duration:
        print(f"[Voice] ℹ️  Trimming to {max_duration}s")
        full_audio = full_audio[:int(max_duration * SAMPLE_RATE)]
    
    print("[Voice] ✓ Recording valid")
    return full_audio


def list_audio_devices():
    """List all available audio devices with details."""
    print("\n" + "="*70)
    print("🎙️  AUDIO DEVICES")
    print("="*70)
    
    try:
        devices = sd.query_devices()
        
        if not devices:
            print("❌ No audio devices found")
            return
        
        print(f"\nFound {len(devices)} device(s):\n")
        
        input_count = 0
        for i, device in enumerate(devices):
            is_input = device.get('max_input_channels', 0) > 0
            is_output = device.get('max_output_channels', 0) > 0
            
            if is_input:
                input_count += 1
            
            device_type = []
            if is_input:
                device_type.append("INPUT")
            if is_output:
                device_type.append("OUTPUT")
            
            type_str = "/".join(device_type) if device_type else "UNKNOWN"
            
            print(f"  [{i}] {device['name']}")
            print(f"      Type: {type_str}")
            print(f"      Channels: In={device.get('max_input_channels', 0)}, "
                  f"Out={device.get('max_output_channels', 0)}")
            print(f"      Sample Rate: {device.get('default_samplerate', 'N/A')} Hz")
            
            # Mark default
            try:
                default_input = sd.default.device[0]
                if i == default_input:
                    print(f"      ⭐ DEFAULT INPUT")
            except:
                pass
            
            print()
        
        print(f"Total input devices: {input_count}")
        
        if input_count == 0:
            print("\n❌ WARNING: No microphone (input device) found!")
            print("   Please connect a microphone to use voice recognition.")
        
    except Exception as e:
        print(f"❌ Error listing devices: {e}")
    
    print("="*70 + "\n")


if __name__ == "__main__":
    print("Microphone Fix Module Test\n")
    
    # List devices
    list_audio_devices()
    
    # Check availability
    available, device_info, error = check_microphone_availability()
    if available:
        print(f"✓ Microphone available: {device_info['name']}")
        print(f"  Channels: {device_info.get('max_input_channels', 0)}")
        print(f"  Sample Rate: {device_info.get('default_samplerate', 0)} Hz")
    else:
        print(f"✗ Microphone not available: {error}")
    
    print("\nTest complete.")
