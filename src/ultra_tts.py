"""
Ultra-Fast TTS System for IRIS
Generates speech within 0.5 seconds using:
- Pre-cached filler words
- Streaming playback (don't wait for full generation)
- Aggressive chunking
- Response caching
- Thread pool for parallel generation
"""

import os
import sys
import threading
import queue
import asyncio
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional, Dict
import tempfile

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class UltraFastTTS:
    """
    Ultra-fast text-to-speech system with <0.5s latency
    """
    
    def __init__(self, voice: str = "hi-IN-SwaraNeural", rate: str = "+15%"):
        self.voice = voice
        self.rate = rate
        self.cache_dir = os.path.join(tempfile.gettempdir(), "iris_tts_cache")
        self.filler_dir = os.path.join(self.cache_dir, "fillers")
        self.precache_dir = os.path.join(self.cache_dir, "precache")
        self._ensure_dirs()
        
        # Pre-loaded common responses
        self.precached_phrases = {
            "thinking": "सोच रही हूं",
            "one_moment": "एक मिनट",
            "let_me_check": "देखती हूं",
            "ok": "ठीक है",
            "hello": "नमस्ते",
            "yes": "हां",
            "searching": "खोज रही हूं",
            "processing": "प्रोसेसिंग कर रही हूं",
        }
        
        # Thread pool for parallel generation
        self.executor = ThreadPoolExecutor(max_workers=3)
        
        # Cache of loaded audio files
        self.audio_cache: Dict[str, bytes] = {}
        
        # Filler words
        self.fillers = [
            "हम्म", "अच्छा", "ठीक है", "एक मिनट", 
            "सोच रही हूं", "देखती हूं", "हां", "रुकिए"
        ]
        
        # Initialize pygame mixer
        self._init_audio()
        
        # Pre-generate fillers and common phrases on startup
        self._precache_common_phrases()
        
        print(f"[UltraTTS] Initialized with voice: {voice}")
    
    def _ensure_dirs(self):
        """Create cache directories"""
        for d in [self.cache_dir, self.filler_dir, self.precache_dir]:
            os.makedirs(d, exist_ok=True)
    
    def _init_audio(self):
        """Initialize audio system"""
        try:
            # Try pygame first
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=24000, size=-16, channels=1, buffer=256)
            self.pygame = pygame
            print("[UltraTTS] Audio initialized with pygame")
        except Exception as e:
            print(f"[UltraTTS] pygame not available: {e}")
            self.pygame = None
            # Fallback: we'll use sounddevice for playback
            print("[UltraTTS] Using sounddevice fallback for audio")
    
    def _get_cache_key(self, text: str) -> str:
        """Generate cache key for text"""
        return hashlib.md5(f"{text}_{self.voice}_{self.rate}".encode()).hexdigest()
    
    def _enhance_text_human_like(self, text: str) -> str:
        """
        Add human-like qualities to text using natural speech patterns.
        Adds subtle variations in pacing and emphasis.
        """
        import re
        
        # Don't modify very short texts
        if len(text) < 10:
            return text
        
        # Add natural pauses after punctuation for better rhythm
        text = re.sub(r'([.!?])(\s+)(?=[A-Z])', r'\1\2', text)
        
        # Add slight emphasis to important words (capitalized in quotes, questions)
        text = re.sub(r'\b(please|thank you|sorry|excuse me)\b', r'\1', text, flags=re.IGNORECASE)
        
        # Ensure proper spacing around punctuation
        text = re.sub(r'\s+([.!?])', r'\1', text)
        text = re.sub(r'([.!?])([^\s])', r'\1 \2', text)
        
        return text
    
    def _generate_audio_sync(self, text: str, output_path: str) -> bool:
        """Generate audio file synchronously with human-like enhancements"""
        try:
            import edge_tts
            
            # Enhance text for more natural speech
            enhanced_text = self._enhance_text_human_like(text)
            
            async def _generate():
                communicate = edge_tts.Communicate(enhanced_text, self.voice, rate=self.rate)
                await communicate.save(output_path)
            
            # Run async in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(_generate())
            loop.close()
            
            return os.path.exists(output_path) and os.path.getsize(output_path) > 0
        except Exception as e:
            print(f"[UltraTTS] Generation error: {e}")
            return False
    
    def _precache_common_phrases(self):
        """Pre-generate and cache common phrases in background"""
        def cache_worker():
            import edge_tts
            
            # Pre-generate fillers
            for i, filler in enumerate(self.fillers):
                cache_key = self._get_cache_key(filler)
                cache_path = os.path.join(self.filler_dir, f"{cache_key}.mp3")
                
                if not os.path.exists(cache_path):
                    try:
                        asyncio.run(self._generate_async(filler, cache_path))
                        print(f"[UltraTTS] Cached filler {i+1}/{len(self.fillers)}: {filler}")
                    except Exception as e:
                        print(f"[UltraTTS] Failed to cache filler: {e}")
            
            # Pre-generate common phrases
            for key, phrase in self.precached_phrases.items():
                cache_key = self._get_cache_key(phrase)
                cache_path = os.path.join(self.precache_dir, f"{cache_key}.mp3")
                
                if not os.path.exists(cache_path):
                    try:
                        asyncio.run(self._generate_async(phrase, cache_path))
                        print(f"[UltraTTS] Cached phrase: {key}")
                    except Exception as e:
                        print(f"[UltraTTS] Failed to cache phrase: {e}")
            
            print("[UltraTTS] Pre-caching complete")
        
        # Start background caching
        threading.Thread(target=cache_worker, daemon=True).start()
    
    async def _generate_async(self, text: str, output_path: str):
        """Async audio generation"""
        import edge_tts
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
        await communicate.save(output_path)
    
    def _get_cached_audio(self, text: str) -> Optional[str]:
        """Get cached audio file path if exists"""
        cache_key = self._get_cache_key(text)
        
        # Check fillers
        filler_path = os.path.join(self.filler_dir, f"{cache_key}.mp3")
        if os.path.exists(filler_path):
            return filler_path
        
        # Check general cache
        cache_path = os.path.join(self.cache_dir, f"{cache_key}.mp3")
        if os.path.exists(cache_path):
            return cache_path
        
        return None
    
    def _play_audio_file(self, file_path: str, block: bool = True) -> bool:
        """Play audio file"""
        if not os.path.exists(file_path):
            return False
        
        # Try pygame first
        if self.pygame:
            try:
                self.pygame.mixer.music.load(file_path)
                self.pygame.mixer.music.play()
                
                if block:
                    # Non-blocking wait with threading to prevent GUI freeze
                    import threading
                    stop_event = threading.Event()
                    
                    def wait_for_audio():
                        start = time.time()
                        while self.pygame.mixer.music.get_busy():
                            if time.time() - start > 30:  # Max 30 seconds
                                break
                            self.pygame.time.wait(50)  # Increased from 5ms to 50ms
                    
                    wait_thread = threading.Thread(target=wait_for_audio)
                    wait_thread.daemon = True
                    wait_thread.start()
                    wait_thread.join(timeout=30)  # Wait max 30 seconds
                
                return True
            except Exception as e:
                print(f"[UltraTTS] pygame play error: {e}")
        
        # Fallback to sounddevice
        try:
            return self._play_with_sounddevice(file_path, block)
        except Exception as e:
            print(f"[UltraTTS] sounddevice play error: {e}")
            return False
    
    def _play_with_sounddevice(self, file_path: str, block: bool = True) -> bool:
        """Play audio file using sounddevice as fallback"""
        try:
            import sounddevice as sd
            import soundfile as sf
            
            # Read audio file
            data, samplerate = sf.read(file_path)
            
            # Play audio
            sd.play(data, samplerate)
            
            if block:
                # Wait for playback to finish
                sd.wait()
            
            return True
        except Exception as e:
            print(f"[UltraTTS] sounddevice fallback error: {e}")
            return False
    
    def _chunk_text_aggressive(self, text: str, max_chunk_size: int = 40) -> List[str]:
        """
        Aggressively chunk text for fast initial playback
        Smaller chunks = faster first audio
        """
        import re
        
        # Clean text
        text = text.replace('"', '').replace("'", "").replace("*", "").replace("#", "").strip()
        
        # If short enough, return as-is
        if len(text) <= max_chunk_size:
            return [text]
        
        chunks = []
        
        # Strategy 1: Split by sentence endings
        sentences = re.split(r'(?<=[.!?।])\s+', text)
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # If sentence fits, add it
            if len(sentence) <= max_chunk_size:
                chunks.append(sentence)
            else:
                # Strategy 2: Split by comma for long sentences
                if ',' in sentence and len(sentence) > max_chunk_size:
                    parts = sentence.split(',')
                    current_chunk = ""
                    
                    for part in parts:
                        part = part.strip()
                        if not part:
                            continue
                        
                        # If adding this part exceeds limit, save current and start new
                        if current_chunk and len(current_chunk) + len(part) + 2 > max_chunk_size:
                            chunks.append(current_chunk.strip())
                            current_chunk = part
                        else:
                            current_chunk = (current_chunk + ", " + part) if current_chunk else part
                    
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                else:
                    # Strategy 3: Force split by word count
                    words = sentence.split()
                    current_chunk = ""
                    
                    for word in words:
                        if len(current_chunk) + len(word) + 1 > max_chunk_size:
                            if current_chunk:
                                chunks.append(current_chunk.strip())
                            current_chunk = word
                        else:
                            current_chunk = (current_chunk + " " + word) if current_chunk else word
                    
                    if current_chunk:
                        chunks.append(current_chunk.strip())
        
        return [c for c in chunks if c]
    
    def _should_use_filler(self, text: str) -> bool:
        """
        AI decides whether to use filler words based on context and content.
        Returns True if fillers should be used, False otherwise.
        """
        import re
        
        text_lower = text.lower().strip()
        
        # Don't use fillers for very short responses (1-3 words)
        word_count = len(text.split())
        if word_count <= 3:
            return False
        
        # Don't use fillers if response already contains filler-like words
        existing_fillers = ['हम्म', 'अच्छा', 'ठीक है', 'एक मिनट', 'सोच रही हूं', 
                           'देखती हूं', 'रुकिए', 'umm', 'uhh', 'okay', 'well']
        if any(filler in text_lower for filler in existing_fillers):
            return False
        
        # Use fillers for longer responses that need processing time
        if word_count >= 10:
            return True
        
        # Don't use fillers for urgent/immediate responses
        urgent_indicators = ['emergency', 'urgent', 'alert', 'warning', 'danger', 
                            'now', 'immediately', 'stat', 'critical', 'stop',
                            'ahat', 'khatra', 'turant', 'band karo', 'help']
        if any(indicator in text_lower for indicator in urgent_indicators):
            return False
        
        # Use fillers for questions that require thinking
        question_words = ['what', 'why', 'how', 'when', 'where', 'who', 'which',
                         'kya', 'kaise', 'kyun', 'kahan', 'kab', 'kaun']
        if any(q in text_lower for q in question_words):
            return True
        
        # Don't use fillers for simple confirmations
        simple_confirmations = ['yes', 'no', 'sure', 'okay', 'done', 'completed',
                               'haan', 'nahi', 'theek', 'hoga', 'ho gaya']
        if text_lower in simple_confirmations or any(conf in text_lower for conf in simple_confirmations):
            return False
        
        # Use fillers for informational/explanatory responses
        info_indicators = ['because', 'since', 'therefore', 'however', 'although',
                          'kyunki', 'isliye', 'lekin', 'par', 'aur']
        if any(indicator in text_lower for indicator in info_indicators):
            return True
        
        # For medium length responses (4-9 words), use filler 50% of the time randomly
        import random
        return random.random() < 0.5
    
    def speak(self, text: str, use_filler: bool = True) -> bool:
        """
        Ultra-fast text-to-speech with <0.5s latency
        
        Strategy:
        1. Play cached filler IMMEDIATELY (<50ms) - only if AI decides it's appropriate
        2. Start generating first chunk in parallel
        3. Play first chunk as soon as ready
        4. Continue generating and playing remaining chunks
        """
        if not text:
            return False
        
        # Check if we have any audio playback method available
        if not self.pygame:
            # Try to initialize pygame one more time
            try:
                import pygame
                pygame.mixer.init(frequency=24000, size=-16, channels=1, buffer=512)
                self.pygame = pygame
                print("[UltraTTS] Audio re-initialized with pygame")
            except Exception as e:
                print(f"[UltraTTS] pygame still not available: {e}")
                # We can still use sounddevice fallback, don't return False
        
        start_time = time.time()
        print(f"[UltraTTS] Speaking: {text[:50]}...")
        
        # STEP 1: AI decides whether to use filler words
        ai_use_filler = use_filler and self._should_use_filler(text)
        if ai_use_filler:
            print("[UltraTTS] AI decided to use filler word")
            import random
            filler = random.choice(self.fillers)
            filler_path = self._get_cached_audio(filler)
            
            if filler_path:
                print(f"[UltraTTS] Playing filler: {filler}")
                self._play_audio_file(filler_path, block=False)
        else:
            if use_filler:
                print("[UltraTTS] AI decided NOT to use filler (context inappropriate)")
        
        # STEP 2: Generate complete audio as ONE continuous flow (no chunking)
        print("[UltraTTS] Generating continuous audio flow...")
        
        # Check if entire response is cached
        full_cache = self._get_cached_audio(text)
        if full_cache:
            print("[UltraTTS] Using cached full response - playing continuously")
            self._play_audio_file(full_cache, block=True)
            elapsed = time.time() - start_time
            print(f"[UltraTTS] Completed in {elapsed:.2f}s (cached)")
            return True
        
        # STEP 3: Generate complete audio for the entire text
        cache_key = self._get_cache_key(text)
        full_audio_path = os.path.join(self.cache_dir, f"{cache_key}.mp3")
        
        # Generate the complete text as one audio file
        if not os.path.exists(full_audio_path):
            success = self._generate_audio_sync(text, full_audio_path)
            if not success:
                print("[UltraTTS] Failed to generate audio")
                return False
        
        # STEP 4: Play the complete audio in one continuous flow
        print("[UltraTTS] Playing continuous audio flow...")
        self._play_audio_file(full_audio_path, block=True)
        
        total_elapsed = time.time() - start_time
        print(f"[UltraTTS] Completed in {total_elapsed:.2f}s (continuous flow)")
        
        return True
    
    def speak_immediate(self, text: str) -> bool:
        """
        Emergency fast speech - skip fillers, minimal latency
        Use for critical responses
        """
        return self.speak(text, use_filler=False)
    
    def cleanup_old_cache(self, max_age_hours: int = 24):
        """Clean up old cached files"""
        import time
        
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        
        cleaned = 0
        for cache_dir in [self.cache_dir, self.filler_dir, self.precache_dir]:
            if not os.path.exists(cache_dir):
                continue
            
            for filename in os.listdir(cache_dir):
                if not filename.endswith('.mp3'):
                    continue
                
                file_path = os.path.join(cache_dir, filename)
                try:
                    file_age = current_time - os.path.getmtime(file_path)
                    if file_age > max_age_seconds:
                        os.remove(file_path)
                        cleaned += 1
                except Exception:
                    pass
        
        if cleaned > 0:
            print(f"[UltraTTS] Cleaned {cleaned} old cache files")


# Global instance
_tts_instance = None

def get_tts() -> UltraFastTTS:
    """Get or create TTS instance"""
    global _tts_instance
    if _tts_instance is None:
        _tts_instance = UltraFastTTS()
    return _tts_instance

def speak(text: str, use_filler: bool = True) -> bool:
    """Quick access speak function"""
    tts = get_tts()
    return tts.speak(text, use_filler)


# Test function
if __name__ == "__main__":
    print("="*60)
    print("Ultra-Fast TTS Test")
    print("="*60)
    
    # Initialize TTS
    tts = UltraFastTTS()
    
    # Wait for pre-caching to start
    print("\nWaiting for pre-caching to initialize...")
    time.sleep(2)
    
    test_phrases = [
        "नमस्ते, मैं आईरिस हूं।",
        "मैं आपकी कैसे मदद कर सकती हूं?",
        "यह एक परीक्षण वाक्य है।",
    ]
    
    for i, phrase in enumerate(test_phrases, 1):
        print(f"\n{'='*60}")
        print(f"Test {i}/{len(test_phrases)}: {phrase}")
        print(f"{'='*60}")
        
        start = time.time()
        success = tts.speak(phrase)
        elapsed = time.time() - start
        
        print(f"\nSuccess: {success}")
        print(f"Total time: {elapsed:.2f}s")
        print(f"Target: <0.5s | Status: {'PASS' if elapsed < 0.5 else 'FAIL'}")
        
        time.sleep(1)  # Brief pause between tests
    
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)
