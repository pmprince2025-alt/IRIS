"""
Microphone Test and Calibration Tool for IRIS
IRIS के लिए माइक्रोफोन टेस्ट और कैलिब्रेशन टूल

Usage:
    python test_mic.py

This will test your microphone and help calibrate the speech detection threshold.
"""

import sounddevice as sd
import numpy as np
import time
import sys

# Audio settings
SAMPLE_RATE = 16000
CHANNELS = 1

print("="*70)
print("🎙️  माइक्रोफोन टेस्ट - MICROPHONE TEST")
print("="*70)
print("\nThis tool will help you test and calibrate your microphone.")
print("यह टूल आपके माइक्रोफोन को टेस्ट और कैलिब्रेट करने में मदद करेगा।\n")

def list_microphones():
    """List all available microphones"""
    print("📋 उपलब्ध माइक्रोफोन - Available Microphones:")
    print("-" * 70)
    
    devices = sd.query_devices()
    input_devices = [d for d in devices if d['max_input_channels'] > 0]
    
    if not input_devices:
        print("❌ कोई माइक्रोफोन नहीं मिला - No microphones found!")
        return None
    
    for i, device in enumerate(input_devices):
        print(f"  [{i}] {device['name']}")
        print(f"      Max Input Channels: {device['max_input_channels']}")
        print(f"      Default Sample Rate: {device['default_samplerate']} Hz")
        print()
    
    return input_devices

def test_microphone_realtime():
    """Test microphone with real-time volume display"""
    print("\n🎤 माइक्रोफोन टेस्ट शुरू हो रहा है - Starting Microphone Test")
    print("="*70)
    print("Speak into your microphone and watch the volume meter.")
    print("बोलिए और वॉल्यूम मीटर देखिए।")
    print("Press Ctrl+C to stop the test. (टेस्ट रोकने के लिए Ctrl+C दबाएं)")
    print("="*70 + "\n")
    
    volume_history = []
    
    def callback(indata, frames, time_info, status):
        volume = np.abs(indata).mean()
        volume_history.append(volume)
        
        # Create visual volume meter
        max_bars = 40
        bars = min(int(volume * 200), max_bars)
        
        # Color coding
        if volume < 0.01:
            color = "🔴"  # Red - too quiet
            status_text = "TOO QUIET - बहुत धीमा"
        elif volume < 0.05:
            color = "🟡"  # Yellow - quiet
            status_text = "QUIET - धीमा"
        elif volume < 0.15:
            color = "🟢"  # Green - good
            status_text = "GOOD - अच्छा"
        else:
            color = "🔵"  # Blue - loud
            status_text = "LOUD - तेज"
        
        bar_str = "█" * bars + "░" * (max_bars - bars)
        print(f"\r{color} [{bar_str}] {volume:.4f} - {status_text}", end="", flush=True)
    
    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, 
                           dtype='float32', callback=callback):
            print("Recording... (रिकॉर्डिंग हो रही है)\n")
            
            # Run for 10 seconds
            time.sleep(10)
            
    except KeyboardInterrupt:
        print("\n\n🛑 टेस्ट रोका गया - Test stopped by user")
    except Exception as e:
        print(f"\n\n❌ त्रुटि - Error: {e}")
        return None
    
    print("\n")
    return volume_history

def analyze_volume(volume_history):
    """Analyze the recorded volume levels"""
    if not volume_history:
        return
    
    print("="*70)
    print("📊 परिणाम विश्लेषण - ANALYSIS RESULTS")
    print("="*70)
    
    avg_vol = np.mean(volume_history)
    max_vol = np.max(volume_history)
    min_vol = np.min(volume_history)
    median_vol = np.median(volume_history)
    std_vol = np.std(volume_history)
    
    print(f"\n📈 आंकड़े - Statistics:")
    print(f"   Average Volume:   {avg_vol:.4f}")
    print(f"   Maximum Volume:   {max_vol:.4f}")
    print(f"   Minimum Volume:   {min_vol:.4f}")
    print(f"   Median Volume:    {median_vol:.4f}")
    print(f"   Standard Dev:     {std_vol:.4f}")
    
    # Calculate recommended threshold
    recommended_threshold = max(0.015, median_vol + (std_vol * 3))
    recommended_threshold = min(recommended_threshold, 0.15)
    
    print(f"\n🎯 सिफारिश - RECOMMENDATION:")
    print(f"   Recommended Threshold: {recommended_threshold:.4f}")
    
    # Quality assessment
    print(f"\n✅ गुणवत्ता मूल्यांकन - Quality Assessment:")
    
    if max_vol < 0.01:
        print("   🔴 CRITICAL - आपका माइक्रोफोन बहुत धीमा है")
        print("   " + "-"*60)
        print("   समस्या - Problems:")
        print("   • Microphone is too far or muted")
        print("   • Wrong microphone selected")
        print("   • Microphone permissions denied")
        print("\n   समाधान - Solutions:")
        print("   • Speak closer to the microphone (माइक के पास बोलें)")
        print("   • Check if microphone is muted (म्यूट चेक करें)")
        print("   • Check Windows microphone permissions (परमिशन जांचें)")
        print("   • Select correct microphone (सही माइक चुनें)")
        
    elif max_vol < 0.05:
        print("   🟡 LOW - कम आवाज")
        print("   " + "-"*60)
        print("   समस्या - Problems:")
        print("   • Microphone level is low")
        print("   • Distance from microphone")
        print("\n   समाधान - Solutions:")
        print("   • Speak a bit louder (थोड़ा जोर से बोलें)")
        print("   • Move closer to microphone (माइक के पास आएं)")
        print("   • Increase microphone volume in Windows settings")
        
    elif max_vol > 0.3:
        print("   🟠 LOUD - बहुत तेज")
        print("   " + "-"*60)
        print("   समस्या - Problems:")
        print("   • Microphone too close or too loud")
        print("   • Microphone gain too high")
        print("\n   समाधान - Solutions:")
        print("   • Speak softer (धीरे बोलें)")
        print("   • Move away from microphone (माइक से दूर हटें)")
        print("   • Reduce microphone gain in Windows")
        
    else:
        print("   🟢 GOOD - अच्छी आवाज")
        print("   " + "-"*60)
        print("   ✓ Your microphone is working properly")
        print("   ✓ Volume levels are in good range")
        print("   ✓ IRIS should be able to recognize your speech")
    
    print("\n" + "="*70)
    print(f"💾 assistant.py में यह लाइन जोड़ें:")
    print(f"   MANUAL_THRESHOLD = {recommended_threshold:.4f}")
    print("="*70)

def calibrate_step_by_step():
    """Step-by-step calibration process"""
    print("\n" + "="*70)
    print("🔧 स्टेप-बाई-स्टेप कैलिब्रेशन - STEP-BY-STEP CALIBRATION")
    print("="*70)
    
    input("\nPress Enter when ready... (तैयार होने पर Enter दबाएं)")
    
    print("\nचरण 1: शांत वातावरण में कैलिब्रेशन - Step 1: Silent Calibration")
    print("-" * 70)
    print("Stay completely silent for 2 seconds...")
    print("2 सेकंड के लिए पूरी तरह शांत रहें...\n")
    
    silent_volumes = []
    
    def silent_callback(indata, frames, time_info, status):
        volume = np.abs(indata).mean()
        silent_volumes.append(volume)
    
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, 
                       dtype='float32', callback=silent_callback):
        time.sleep(2)
    
    noise_floor = np.median(silent_volumes)
    print(f"✓ Background noise: {noise_floor:.4f}")
    
    input("\nPress Enter to continue... (जारी रखने के लिए Enter दबाएं)")
    
    print("\nचरण 2: सामान्य आवाज में बोलें - Step 2: Normal Speech")
    print("-" * 70)
    print("Speak normally for 3 seconds...")
    print("3 सेकंड के लिए सामान्य आवाज में बोलें...")
    print("Example: 'Hello, how are you?' or 'नमस्ते, कैसे हैं आप?'\n")
    
    input("Press Enter when ready to speak... (बोलने के लिए तैयार हों तो Enter दबाएं)")
    
    speech_volumes = []
    
    def speech_callback(indata, frames, time_info, status):
        volume = np.abs(indata).mean()
        speech_volumes.append(volume)
    
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, 
                       dtype='float32', callback=speech_callback):
        for i in range(3, 0, -1):
            print(f"Recording in {i}...", end="\r")
            time.sleep(1)
        print("Recording... 🎙️     ")
        time.sleep(3)
    
    print("✓ Done!                       ")
    
    speech_level = np.max(speech_volumes)
    print(f"\n📊 परिणाम - Results:")
    print(f"   Background Noise: {noise_floor:.4f}")
    print(f"   Speech Level:     {speech_level:.4f}")
    print(f"   Signal-to-Noise:  {speech_level/noise_floor:.1f}x")
    
    # Calculate optimal threshold
    optimal_threshold = noise_floor + ((speech_level - noise_floor) * 0.3)
    optimal_threshold = max(0.01, min(optimal_threshold, 0.1))
    
    print(f"\n🎯 सिफारिशी थ्रेशोल्ड - Recommended Threshold: {optimal_threshold:.4f}")
    print("\n💾 Add this line to assistant.py:")
    print(f"   MANUAL_THRESHOLD = {optimal_threshold:.4f}")

def main():
    """Main menu"""
    while True:
        print("\n" + "="*70)
        print("🎙️  मुख्य मेन्यू - MAIN MENU")
        print("="*70)
        print("\n1. 📋 माइक्रोफोन सूची देखें - List Microphones")
        print("2. 🎤 रियल-टाइम वॉल्यूम टेस्ट - Real-time Volume Test")
        print("3. 🔧 स्टेप-बाई-स्टेप कैलिब्रेशन - Step-by-step Calibration")
        print("4. ❌ बाहर निकलें - Exit")
        print()
        
        choice = input("Enter choice (विकल्प दर्ज करें) [1-4]: ").strip()
        
        if choice == "1":
            list_microphones()
        elif choice == "2":
            volumes = test_microphone_realtime()
            if volumes:
                analyze_volume(volumes)
        elif choice == "3":
            calibrate_step_by_step()
        elif choice == "4":
            print("\n👋 धन्यवाद! Thanks!")
            break
        else:
            print("\n❌ गलत विकल्प - Invalid choice")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 धन्यवाद! Thanks!")
    except Exception as e:
        print(f"\n❌ त्रुटि - Error: {e}")
        print("\nसमस्या आ रही है तो यह जांचें:")
        print("• क्या sounddevice इंस्टॉल है? (pip install sounddevice)")
        print("• क्या numpy इंस्टॉल है? (pip install numpy)")
        print("• क्या माइक्रोफोन कनेक्ट है?")
        input("\nPress Enter to exit...")
