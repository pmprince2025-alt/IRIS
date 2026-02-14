"""
Test script for Ultra-Fast TTS System
Tests <0.5 second latency from text to speech
"""

import sys
import os
import time

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ultra_tts import UltraFastTTS

def test_tts_latency():
    """Test TTS latency with various phrases"""
    print("="*70)
    print("ULTRA-FAST TTS LATENCY TEST")
    print("Target: <0.5 seconds from text to first audio")
    print("="*70)
    
    # Initialize TTS
    print("\n[1/3] Initializing Ultra-Fast TTS...")
    start_init = time.time()
    tts = UltraFastTTS()
    init_time = time.time() - start_init
    print(f"✓ Initialized in {init_time:.2f}s")
    
    # Wait for pre-caching to start
    print("\n[2/3] Waiting for pre-cache initialization...")
    time.sleep(3)
    
    # Test phrases of varying length
    test_phrases = [
        ("Short", "नमस्ते।"),
        ("Medium", "मैं आईरिस हूं, आपकी सहायक।"),
        ("Long", "मैं आपकी सहायता के लिए यहाँ हूं। कृपया मुझे बताएं कि मैं आपकी कैसे मदद कर सकती हूं।"),
        ("Cached Short", "ठीक है"),
        ("Cached Medium", "सोच रही हूं"),
        ("New Short", "हां, मैं सुन रही हूं।"),
    ]
    
    print(f"\n[3/3] Running {len(test_phrases)} latency tests...")
    print("-"*70)
    
    results = []
    
    for i, (label, phrase) in enumerate(test_phrases, 1):
        print(f"\nTest {i}/{len(test_phrases)}: {label}")
        print(f"Text: {phrase}")
        
        # Measure total time
        start = time.time()
        success = tts.speak(phrase, use_filler=True)
        elapsed = time.time() - start
        
        # Determine pass/fail
        passed = elapsed < 0.5
        status = "PASS" if passed else "FAIL"
        
        print(f"Total time: {elapsed:.2f}s | Target: <0.5s | Status: {status}")
        
        results.append({
            'label': label,
            'phrase': phrase,
            'time': elapsed,
            'passed': passed,
            'success': success
        })
        
        # Brief pause between tests
        time.sleep(0.5)
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    passed_count = sum(1 for r in results if r['passed'])
    total_count = len(results)
    
    print(f"\nPassed: {passed_count}/{total_count}")
    print(f"Success Rate: {(passed_count/total_count)*100:.1f}%")
    print(f"\nDetailed Results:")
    print("-"*70)
    
    for r in results:
        status_icon = "✓" if r['passed'] else "✗"
        print(f"{status_icon} {r['label']}: {r['time']:.2f}s - {r['phrase'][:30]}...")
    
    avg_time = sum(r['time'] for r in results) / len(results)
    print(f"\nAverage Time: {avg_time:.2f}s")
    print(f"Fastest: {min(r['time'] for r in results):.2f}s")
    print(f"Slowest: {max(r['time'] for r in results):.2f}s")
    
    print("\n" + "="*70)
    if passed_count == total_count:
        print("🎉 ALL TESTS PASSED! TTS is ultra-fast!")
    elif passed_count >= total_count * 0.8:
        print("✓ MOSTLY PASSED - Good performance with some variability")
    else:
        print("⚠ MANY FAILURES - TTS may need optimization")
    print("="*70)

def test_without_filler():
    """Test immediate speech without filler words"""
    print("\n" + "="*70)
    print("TEST: Speech without filler words (fastest mode)")
    print("="*70)
    
    tts = UltraFastTTS()
    time.sleep(2)  # Let pre-caching start
    
    phrase = "तुरंत जवाब।"
    
    print(f"\nSpeaking: {phrase}")
    print("Mode: No filler (fastest)")
    
    start = time.time()
    tts.speak(phrase, use_filler=False)
    elapsed = time.time() - start
    
    print(f"\nTotal time: {elapsed:.2f}s")
    print(f"Target: <0.5s | Status: {'PASS' if elapsed < 0.5 else 'FAIL'}")

def test_caching():
    """Test that caching improves subsequent responses"""
    print("\n" + "="*70)
    print("TEST: Caching Performance")
    print("="*70)
    
    tts = UltraFastTTS()
    time.sleep(2)
    
    phrase = "यह एक परीक्षण वाक्य है।"
    
    print(f"\nPhrase: {phrase}")
    
    # First time (not cached)
    print("\n[1/2] First generation (not cached)...")
    start = time.time()
    tts.speak(phrase)
    first_time = time.time() - start
    print(f"Time: {first_time:.2f}s")
    
    time.sleep(0.5)
    
    # Second time (should be cached)
    print("\n[2/2] Second generation (cached)...")
    start = time.time()
    tts.speak(phrase)
    second_time = time.time() - start
    print(f"Time: {second_time:.2f}s")
    
    improvement = ((first_time - second_time) / first_time) * 100
    print(f"\nImprovement: {improvement:.1f}% faster with caching")

if __name__ == "__main__":
    try:
        print("\n🔊 IRIS Ultra-Fast TTS Testing")
        print("This will test text-to-speech latency\n")
        
        input("Press Enter to start testing (make sure your volume is up)...")
        
        # Run all tests
        test_tts_latency()
        test_without_filler()
        test_caching()
        
        print("\n" + "="*70)
        print("All tests completed!")
        print("="*70)
        
    except KeyboardInterrupt:
        print("\n\nTesting interrupted by user.")
    except Exception as e:
        print(f"\n\nError during testing: {e}")
        import traceback
        traceback.print_exc()
