import os
import json
import requests
import sounddevice as sd
import numpy as np
import time
import queue
import sys
import tempfile
import wave
import subprocess
import datetime
import threading
import webbrowser
import asyncio
import edge_tts
try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False
    print("[Warning] pygame not available - audio playback may be limited")
import openpyxl
import re
import io
import comtypes
import hashlib
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, IMMDeviceEnumerator, EDataFlow, ERole
import screen_brightness_control as sbc
from AppOpener import open as open_app, close as close_app
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from docx import Document

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ================= TTS CACHE =================
TTS_CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tts_cache")
TTS_CACHE_SIZE = 50  # Max cached responses
tts_cache = {}  # {text_hash: filepath}
# ===========================================

# PyQt6 Imports
from PyQt6.QtWidgets import QApplication, QMainWindow
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtCore import QUrl, QObject, pyqtSlot, pyqtSignal

# ================= CONFIGURATION =================
# Replace with your actual Groq API Key
GROQ_API_KEY = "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"
GROQ_MODEL = "llama-3.1-8b-instant" # Stable fast model

# Piper TTS - Voice model path (using Lessac)
VOICE_MODEL_PATH = r"C:\voice_model\en_US-lessac-medium.onnx"

MIC_DEVICE_ID = None  # None = default input device
conversation_history = []
SAMPLE_RATE = 16000
CHANNELS = 1
audio_queue = queue.Queue()
# =================================================

# --- Backend Logic (formerly assistant.py) ---

def get_volume_interface():
    enumerator = comtypes.CoCreateInstance(
        IMMDeviceEnumerator._iid_,
        IMMDeviceEnumerator,
        CLSCTX_ALL
    )
    device = enumerator.GetDefaultAudioEndpoint(EDataFlow.eRender, ERole.eMultimedia)
    interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

def set_volume(level):
    try:
        volume = get_volume_interface()
        scalar = max(0.0, min(1.0, level / 100.0))
        volume.SetMasterVolumeLevelScalar(scalar, None)
        return f"Volume set to {level}%"
    except Exception as e:
        return f"Error setting volume: {e}"

def change_volume(change):
    try:
        volume = get_volume_interface()
        current = volume.GetMasterVolumeLevelScalar()
        new_level = max(0.0, min(1.0, current + (change / 100.0)))
        volume.SetMasterVolumeLevelScalar(new_level, None)
        return f"Volume changed to {int(new_level*100)}%"
    except Exception as e:
        return f"Error changing volume: {e}"

def set_brightness(level):
    try:
        sbc.set_brightness(level)
        return f"Brightness set to {level}%"
    except Exception as e:
        return f"Error setting brightness: {e}"

def _create_file_internal(file_type, filename, info=""):
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if not filename.endswith(('.xlsx', '.pptx', '.docx')):
        ext = '.xlsx' if file_type == 'excel' else '.pptx' if file_type == 'ppt' else '.docx'
        filename += ext
    path = os.path.join(desktop, filename)
    
    try:
        if file_type == 'excel':
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Iris Sheet"
            ws["A1"] = "IRIS GENERATED DATA"
            lines = info.split('\n')
            for i, line in enumerate(lines[:20]):
                ws.cell(row=i+2, column=1, value=line)
            wb.save(path)
        elif file_type == 'ppt':
            prs = Presentation()
            info_clean = info.replace('**', '')
            slides_data = re.split(r'\[SLIDE_BREAK\]|\|\||Slide\s*\d+[:|]*|Title\s*\d+[:|]*', info_clean, flags=re.IGNORECASE)
            BG_COLOR = RGBColor(26, 26, 26)
            ACCENT_COLOR = RGBColor(0, 255, 255)
            TEXT_COLOR = RGBColor(240, 240, 240)

            for i, s_data in enumerate(slides_data):
                s_content = s_data.strip()
                if not s_content or len(s_content) < 5: continue
                layout_idx = 0 if i == 0 else 1
                slide = prs.slides.add_slide(prs.slide_layouts[layout_idx])
                try:
                    bg_rect = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
                    bg_rect.fill.solid()
                    bg_rect.fill.fore_color.rgb = BG_COLOR
                    bg_rect.line.fill.background()
                    element = bg_rect._element
                    slide.shapes._spTree.remove(element)
                    slide.shapes._spTree.insert(2, element) 
                except: pass
                try:
                    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, prs.slide_height - Inches(0.12), prs.slide_width, Inches(0.12))
                    bar.fill.solid()
                    bar.fill.fore_color.rgb = ACCENT_COLOR
                    bar.line.fill.background()
                except: pass

                if '|' in s_content:
                    parts = s_content.split('|', 1)
                    title_text, raw_content = parts[0], parts[1]
                else:
                    parts = s_content.split('\n', 1)
                    title_text = parts[0] if parts else "Overview"
                    raw_content = parts[1] if len(parts) > 1 else ""

                def clean_text(t):
                    t = re.sub(r'Slide:|Title:|Subtitle:|Bullet Points:|\[.*?\]|Background Color:|Text Color:', '', t, flags=re.IGNORECASE)
                    return t.strip().strip(':').strip('|').strip()

                final_title = clean_text(title_text)
                final_content = clean_text(raw_content)

                try:
                    title_shape = slide.shapes.title
                    title_shape.text = final_title if final_title else "Information"
                    for p in title_shape.text_frame.paragraphs:
                        p.font.color.rgb = ACCENT_COLOR
                        p.font.bold = True
                        p.font.size = Pt(40) if i == 0 else Pt(32)
                except: pass

                try:
                    if final_content:
                        body_shape = slide.placeholders[1]
                        body_shape.text_frame.word_wrap = True
                        lines = [l.strip().strip('-').strip('*').strip() for l in final_content.split('\n') if l.strip()]
                        body_shape.text_frame.clear()
                        for line in lines:
                            if "COMMAND:" in line.upper() or "SLIDE_BREAK" in line.upper(): continue
                            p = body_shape.text_frame.add_paragraph()
                            p.text = line
                            p.font.color.rgb = TEXT_COLOR
                            p.font.size = Pt(20)
                except: pass
            prs.save(path)
        elif file_type == 'doc':
            doc = Document()
            doc.add_heading(filename.split('.')[0], 0)
            doc.add_paragraph(info)
            doc.add_paragraph("\n-- Generated by Iris AI")
            doc.save(path)
        return f"Successfully created {filename} on your Desktop."
    except Exception as e:
        return f"File Error: {e}"

def control_system(command):
    cmd = command.lower()
    if "volume" in cmd:
        if "mute" in cmd:
            try:
                volume = get_volume_interface()
                volume.SetMute(1, None)
                return "System muted"
            except: return "Could not mute"
        elif "unmute" in cmd:
            try:
                volume = get_volume_interface()
                volume.SetMute(0, None)
                return "System unmuted"
            except: return "Could not unmute"
        elif "set" in cmd and any(c.isdigit() for c in cmd):
            num = int(re.search(r'\d+', cmd).group())
            return set_volume(num)
        elif "up" in cmd or "increase" in cmd:
            return change_volume(10)
        elif "down" in cmd or "decrease" in cmd:
            return change_volume(-10)
    elif "brightness" in cmd:
        if "set" in cmd and any(c.isdigit() for c in cmd):
            num = int(re.search(r'\d+', cmd).group())
            return set_brightness(num)
        elif "up" in cmd or "increase" in cmd:
            return set_brightness(min(100, sbc.get_brightness()[0] + 10))
        elif "down" in cmd or "decrease" in cmd:
            return set_brightness(max(0, sbc.get_brightness()[0] - 10))
    elif any(k in cmd for k in ["create", "generate", "make a sheet", "make a slide", "make a document"]):
        f_type = 'excel' if 'excel' in cmd or 'sheet' in cmd or 'xlsx' in cmd else \
                 'ppt' if 'presentation' in cmd or 'ppt' in cmd or 'slide' in cmd else \
                 'doc' if 'word' in cmd or 'document' in cmd or 'docx' in cmd else 'doc'
        words = cmd.split()
        name = "Iris_Generated_File"
        for i, word in enumerate(words):
            if word in ["named", "called"] and i + 1 < len(words):
                name = words[i+1].replace("?", "").replace(".", "")
        return f"CREATE_FILE_SIGNAL:{f_type}|{name}"
    elif "desktop" in cmd or "folder" in cmd:
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        words = cmd.split()
        target = None
        for i, word in enumerate(words):
            if word in ["folder", "directory", "named"] and i + 1 < len(words):
                target = words[i+1].replace("?", "").replace(".", "").strip()
                if target.lower() in ["named", "folder", "of", "a"]: continue
                break
        if not target:
            cleaned = cmd.replace("open ", "").replace("folder ", "").replace("desktop ", "").replace("directory ", "").strip()
            target = cleaned.split()[0] if cleaned else None
        if target:
            target_path = os.path.join(desktop, target)
            if os.path.exists(target_path) and os.path.isdir(target_path):
                files = os.listdir(target_path)
                content_samples = []
                for f in files[:8]:
                    f_path = os.path.join(target_path, f)
                    if os.path.isfile(f_path) and f.lower().endswith(('.txt', '.py', '.md', '.json', '.html')):
                        try:
                            with open(f_path, 'r', encoding='utf-8') as file:
                                content_samples.append(f"--- {f} ---\n{file.read()[:300]}")
                        except: pass
                summary = f"Desktop Folder '{target}' contains: {', '.join(files)}. \n\nCONTENT SNIPPETS:\n" + "\n\n".join(content_samples)
                return f"READ_FOLDER_CONTENT:{summary}"
    elif cmd.startswith(("open", "launch", "start", "run")) or (len(cmd.split()) <= 3 and ("open" in cmd or "launch" in cmd)):
        raw_apps = cmd.replace("open ", "").replace("launch ", "").replace("start ", "").replace("run ", "").replace(" and ", ",").split(",")
        apps = [a.strip() for a in raw_apps if a.strip()]
        results = []
        for app in apps:
            if not app or len(app) < 2: continue
            if "google" in app or "chrome" in app:
                webbrowser.open("https://google.com")
                results.append("Google")
            elif "youtube" in app:
                webbrowser.open("https://youtube.com")
                results.append("YouTube")
            else:
                try:
                    open_app(app, match_closest=True)
                    results.append(app.capitalize())
                except: pass
        if results: return f"Opening: {', '.join(results)}"
    elif "shutdown" in cmd:
        os.system("shutdown /s /t 5")
        return "Shutting down in 5 seconds"
    elif "restart" in cmd:
        os.system("shutdown /r /t 5")
        return "Restarting in 5 seconds"
    return None

def audio_callback(indata, frames, time, status):
    if status: print(status, file=sys.stderr)
    audio_queue.put(indata.copy())

def web_search(query):
    try:
        url = f"https://api.duckduckgo.com/?q={query}&format=json&no_html=1&skip_disambig=1"
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
        if response.status_code == 200:
            data = response.json()
            abstract = data.get("AbstractText", "")
            if abstract: return abstract
            related = data.get("RelatedTopics", [])
            if related and "Text" in related[0]: return related[0]["Text"]
    except Exception as e: return f"Search error: {e}"
    return "No summary found. I will answer based on general knowledge."

def _get_text_hash(text):
    """Generate a short hash for text caching."""
    return hashlib.md5(text.encode()).hexdigest()[:12]

def _get_cached_audio(text_hash):
    """Get cached audio file path if exists."""
    cache_file = os.path.join(TTS_CACHE_DIR, f"{text_hash}.mp3")
    if os.path.exists(cache_file):
        return cache_file
    return None

def _save_to_cache(text_hash, audio_path):
    """Save audio to cache, managing cache size."""
    os.makedirs(TTS_CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(TTS_CACHE_DIR, f"{text_hash}.mp3")
    try:
        import shutil
        shutil.copy(audio_path, cache_file)
        # Clean old cache files if too many
        cache_files = sorted([f for f in os.listdir(TTS_CACHE_DIR) if f.endswith('.mp3')])
        if len(cache_files) > TTS_CACHE_SIZE:
            for old_file in cache_files[:-TTS_CACHE_SIZE]:
                try:
                    os.remove(os.path.join(TTS_CACHE_DIR, old_file))
                except: pass
    except: pass

# Hindi filler words and acknowledgments
FILLER_WORDS = [
    "हम्म",
    "अच्छा",
    "ठीक है",
    "एक मिनट",
    "सोच रही हूं",
    "देखती हूं",
    "हां",
    "रुकिए",
    "समझ गई",
    "बताती हूं",
]

def get_random_filler():
    """Get a random filler word based on context"""
    import random
    return random.choice(FILLER_WORDS)

def _enhance_text_natural(text):
    """Add natural speech patterns to text."""
    import re
    
    if len(text) < 10:
        return text
    
    # Clean up punctuation spacing
    text = re.sub(r'\s+([.!?])', r'\1', text)
    text = re.sub(r'([.!?])([^\s])', r'\1 \2', text)
    
    return text

def _generate_tts(text, voice="hi-IN-SwaraNeural"):
    """Generate TTS audio file using edge-tts with Hindi female voice - natural and slightly faster."""
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tts_output.mp3")
    
    # Enhance text for natural speech
    enhanced_text = _enhance_text_natural(text)
    
    # Use edge-tts with Hindi female voice - faster rate for more natural flow
    async def amain():
        communicate = edge_tts.Communicate(enhanced_text, voice, rate="+15%")
        await communicate.save(output_path)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(amain())
    finally:
        loop.close()
    
    return output_path

def speak(text):
    """Optimized speak function with caching and filler words."""
    print(f"AI: {text}")
    
    # Clean and normalize text
    text_clean = text.replace('"', '').replace("'", "").strip()
    if not text_clean:
        return
    
    # Initialize pygame mixer
    if not PYGAME_AVAILABLE:
        print("[TTS] pygame not available, skipping audio playback")
        return
    
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except Exception as e:
        print(f"Mixer Init Error: {e}")
        return
    
    # Play filler word immediately while generating main response in background
    import threading
    filler_played = threading.Event()
    main_audio_ready = threading.Event()
    main_output_path = [None]  # Use list to store result from thread
    
    def generate_main_audio():
        """Generate main response audio in background"""
        # Check cache first
        text_hash = _get_text_hash(text_clean)
        cached_file = _get_cached_audio(text_hash)
        
        if cached_file:
            print(f"[TTS Cache] Found: {text_hash}")
            main_output_path[0] = cached_file
        else:
            # Generate new audio
            print(f"[TTS] Generating: {len(text_clean)} chars...")
            output_path = _generate_tts(text_clean)
            
            # Save to cache
            if os.path.exists(output_path):
                _save_to_cache(text_hash, output_path)
            main_output_path[0] = output_path
        
        main_audio_ready.set()
    
    # Start generating main audio in background
    gen_thread = threading.Thread(target=generate_main_audio, daemon=True)
    gen_thread.start()
    
    # STEP 1: Play filler word immediately
    filler_word = get_random_filler()
    print(f"[Filler] Playing: {filler_word}")
    
    try:
        async def play_filler():
            filler_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "filler_temp.mp3")
            communicate = edge_tts.Communicate(filler_word, "hi-IN-MadhurNeural", rate="+5%")
            await communicate.save(filler_file)
            return filler_file
        
        # Generate and play filler
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        filler_file = loop.run_until_complete(play_filler())
        loop.close()
        
        if os.path.exists(filler_file):
            pygame.mixer.music.load(filler_file)
            pygame.mixer.music.play()
            # Wait for filler to finish (max 2 seconds)
            import time
            filler_start = time.time()
            while pygame.mixer.music.get_busy() and time.time() - filler_start < 2:
                pygame.time.wait(10)
            pygame.mixer.music.unload()
            try:
                os.remove(filler_file)
            except:
                pass
    except Exception as e:
        print(f"[Filler] Error playing filler: {e}")
    
    filler_played.set()
    
    # STEP 2: Wait for main audio generation and play it
    try:
        # Wait for main audio to be ready (with timeout)
        import time
        wait_start = time.time()
        while not main_audio_ready.is_set() and time.time() - wait_start < 30:
            time.sleep(0.1)
        
        if main_output_path[0] and os.path.exists(main_output_path[0]):
            pygame.mixer.music.load(main_output_path[0])
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.wait(20)
            pygame.mixer.music.unload()
    except Exception as e:
        print(f"(TTS Play Error: {e})")

def ask_groq(text):
    if not GROQ_API_KEY or GROQ_API_KEY == "YOUR_GROQ_API_KEY":
        return "Please set your GROQ_API_KEY."
    text_low = text.lower()
    context = ""
    is_creation = any(k in text_low for k in ["create", "generate", "sheet", "ppt", "document", "powerpoint"])
    is_system = any(k in text_low for k in ["volume", "brightness", "mute", "unmute", "open", "launch", "close", "restart", "shutdown", "desktop", "folder"])
    is_search = any(k in text_low for k in ["search", "google", "who is", "what is"])
    system_prompt = "You are Iris, a versatile personal assistant dedicated to helping your owner with day-to-day work, organization, and productivity. Understand Hindi/English but ALWAYS reply in English. Concise (15 words max)."
    if is_creation or is_system:
        result = control_system(text)
        if result:
            if result.startswith("READ_FOLDER_CONTENT:"):
                context = f"\n\nLocal File Data:\n{result.replace('READ_FOLDER_CONTENT:', '')}"
            elif result.startswith("CREATE_FILE_SIGNAL:"):
                system_prompt = "You are Iris, a Professional Senior PPT Designer. To build a deck, use: COMMAND:CREATION|ppt|Name|Title 1|Body [SLIDE_BREAK] Title 2|Body. CRITICAL: Use ONLY [SLIDE_BREAK] to split slides. Presentation target is Dark Theme. Be detailed (300 words max)."
                sig, data = result.split(":")
                f_type, f_name = data.split("|")
                context = f"\n\nCOMMAND: CREATE_FILE | TYPE: {f_type} | NAME: {f_name}"
            else: return result
    if is_search:
        query = text.replace("search the web for", "").replace("search", "").strip()
        search_result = web_search(query)
        context = f"\nContext: {search_result}"
    url = "https://api.groq.com/openai/v1/chat/completions"
    global conversation_history
    history_window = conversation_history[-8:]
    messages = [{"role": "system", "content": f"{system_prompt}{context}"}]
    messages.extend(history_window)
    messages.append({"role": "user", "content": text})
    payload = {"model": GROQ_MODEL, "messages": messages, "temperature": 0.0}
    try:
        response = requests.post(url, headers={"Authorization": f"Bearer {GROQ_API_KEY}"}, json=payload, timeout=12)
        data = response.json()
        choices = data.get('choices')
        if choices and len(choices) > 0:
            reply = choices[0].get('message', {}).get('content', "No content returned.")
            processed_reply = reply.replace("**", "").strip()
            if "COMMAND:" in processed_reply.upper():
                try:
                    clean_reply = processed_reply.replace("COMMAND: ", "COMMAND:").replace("CREATE_FILE", "CREATION")
                    if "COMMAND:CREATION" in clean_reply.upper():
                        parts = clean_reply.split("|")
                        def extract_value(raw): return raw.split(":", 1)[-1].strip() if ":" in raw else raw.strip()
                        f_type = extract_value(parts[1]).lower()
                        f_name = extract_value(parts[2])
                        f_info = "|".join(parts[3:]).strip()
                        if "CONTENT:" in f_info: f_info = f_info.split("CONTENT:", 1)[-1].strip()
                        exec_status = _create_file_internal(f_type, f_name, f_info)
                        final_msg = f"{exec_status} (Auto-formatted)"
                        conversation_history.append({"role": "user", "content": text})
                        conversation_history.append({"role": "assistant", "content": final_msg})
                        return final_msg
                except Exception as e: print(f"Parser Error: {e}")
            conversation_history.append({"role": "user", "content": text})
            conversation_history.append({"role": "assistant", "content": reply})
            return reply
        error_msg = data.get('error', {}).get('message', 'Unknown API Error')
        return f"Error: {error_msg}"
    except Exception as e: return "Connection error. Please try again."

def _get_input_device_id():
    """Get a working input device ID"""
    # If a specific device is configured, try to use it
    if MIC_DEVICE_ID is not None:
        try:
            sd.query_devices(MIC_DEVICE_ID, kind='input')
            print(f"[Audio] Using configured microphone device: {MIC_DEVICE_ID}")
            return MIC_DEVICE_ID
        except ValueError:
            print(f"[Audio] Configured device {MIC_DEVICE_ID} not available, using default")
    
    # Try to find the default input device
    try:
        devices = sd.query_devices()
        # Find first input device
        for i, device in enumerate(devices):
            if device['max_input_channels'] > 0:
                print(f"[Audio] Using default microphone: {device['name']} (device {i})")
                return i
    except Exception as e:
        print(f"[Audio] Error finding microphone: {e}")
    
    print("[Audio] WARNING: No microphone found! Using system default.")
    return None

def calibrate_mic(duration=0.8):
    """Enhanced calibration for Hindi speech"""
    print("[Hindi] माइक्रोफोन कैलिब्रेट हो रहा है...")
    print("[Audio] Calibrating - please wait...")
    device_id = _get_input_device_id()
    buffer = []

    def callback(indata, frames, time, status):
        if status:
            print(f"[Audio] Status: {status}")
        buffer.append(np.abs(indata).mean())

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=callback, device=device_id):
            sd.sleep(int(duration * 1000))
    except Exception as e:
        print(f"[Audio] ERROR: Cannot open microphone: {e}")
        print("[Audio] Please check your microphone settings and permissions.")
        return 0.02  # Return default threshold

    if not buffer:
        print("[Audio] WARNING: No audio data captured during calibration")
        return 0.02

    avg_noise = np.mean(buffer)
    max_noise = np.max(buffer)
    print(f"[Audio] Noise Level: Avg={avg_noise:.6f}, Max={max_noise:.6f}")

    # Use a reasonable threshold (0.01 minimum for better detection)
    threshold = max(0.01, max_noise * 3.0)
    print(f"[Audio] Threshold set to: {threshold:.6f}")
    print("[Audio] Ready - you can speak now!")
    return threshold

def record_audio(max_duration=12, silence_duration=1.0, min_speech_duration=0.5):
    """Enhanced recording with better error handling"""
    device_id = _get_input_device_id()

    # 1. Quick Calibration
    threshold = calibrate_mic(0.3)
    print(f"[Audio] Listening... (Threshold: {threshold:.4f})")
    print("[Hindi] सुन रही हूं... बोलिए!")

    # Clear audio queue
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            break

    recorded_chunks = []
    silence_samples = 0
    speech_started = False
    speech_samples = 0
    max_silence_samples = int(silence_duration * SAMPLE_RATE)
    min_speech_samples = int(min_speech_duration * SAMPLE_RATE)
    max_samples = int(max_duration * SAMPLE_RATE)

    # Timeout (8 seconds to wait for speech)
    wait_start_time = time.time()

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=audio_callback, device=device_id):
            total_samples = 0
            last_debug_time = time.time()

            while total_samples < max_samples:
                try:
                    # Debug output every 2 seconds
                    if time.time() - last_debug_time > 2.0:
                        print(f"[Audio] Still listening... ({int(time.time() - wait_start_time)}s elapsed)")
                        last_debug_time = time.time()

                    # If we haven't started speech and timed out
                    if not speech_started and (time.time() - wait_start_time) > 8.0:
                        print("[Audio] Timeout - no speech detected")
                        print("[Hindi] कोई आवाज नहीं सुनी")
                        break

                    chunk = audio_queue.get(timeout=0.05)
                    volume = np.abs(chunk).mean()

                    # Speech Detection
                    if not speech_started:
                        if volume > threshold:
                            speech_started = True
                            print(f"[Audio] SPEECH DETECTED! (Volume: {volume:.4f})")
                            print(f"[Hindi] आवाज सुनी!")
                            if len(recorded_chunks) > 5:
                                recorded_chunks = recorded_chunks[-5:]  # Keep last 5 chunks
                        else:
                            # Keep a rolling buffer of pre-speech audio
                            recorded_chunks.append(chunk)
                            if len(recorded_chunks) > 10:
                                recorded_chunks.pop(0)
                            continue

                    # Recording speech
                    recorded_chunks.append(chunk)
                    total_samples += len(chunk)

                    # Silence Detection
                    if volume < threshold * 0.6:
                        silence_samples += len(chunk)
                        if silence_samples >= max_silence_samples:
                            if speech_samples >= min_speech_samples:
                                print("[Audio] Speech complete - processing...")
                                print("[Hindi] समाप्त")
                                break
                            else:
                                # Too short - false trigger
                                print(f"[Audio] Speech too short ({speech_samples/SAMPLE_RATE:.1f}s), continuing...")
                                speech_started = False
                                recorded_chunks = recorded_chunks[-5:]
                                speech_samples = 0
                                silence_samples = 0
                    else:
                        silence_samples = max(0, silence_samples - len(chunk) // 2)
                        speech_samples += len(chunk)

                except queue.Empty:
                    if not speech_started:
                        continue
                    break

    except Exception as e:
        print(f"[Audio] ERROR in record_audio: {e}")
        import traceback
        traceback.print_exc()
        return None

    if not recorded_chunks:
        print("[Audio] No audio recorded")
        return None

    if not speech_started:
        print("[Audio] Speech was not detected")
        return None

    audio_data = np.concatenate(recorded_chunks)
    duration = len(audio_data) / SAMPLE_RATE
    print(f"[Audio] Recorded {duration:.2f} seconds of audio")

    return audio_data

def transcribe_with_groq(audio_data):
    """Enhanced Hindi transcription with better accuracy"""
    # Enhanced audio preprocessing
    max_vol = np.max(np.abs(audio_data))
    if max_vol > 0:
        audio_data = audio_data / max_vol
    
    # Boost volume for Hindi
    audio_data = audio_data * 1.2
    audio_data = np.clip(audio_data, -1.0, 1.0)
    
    audio_int16 = (audio_data * 32767).astype(np.int16)
    byte_io = io.BytesIO()
    with wave.open(byte_io, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_int16.tobytes())
    byte_io.seek(0)
    
    try:
        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
        
        # Enhanced Hindi prompt
        hindi_prompt = """IRIS, ek Hindi voice assistant jo Hindi, English, Hinglish sab samajhti hai.
        Common commands: volume badhao/ghatao, brightness badhao, file banayo, message bhejo,
        whatsapp kholo, google kholo, youtube kholo, band karo, restart karo.
        Recognize Indian names, numbers, and mixed Hindi-English speech accurately."""
        
        files = {
            'file': ('audio.wav', byte_io, 'audio/wav'),
            'model': (None, 'whisper-large-v3-turbo'),
            'response_format': (None, 'json'),
            'language': (None, 'hi'),
            'temperature': (None, '0.0'),
            'prompt': (None, hindi_prompt)
        }
        
        print("[Hindi STT] Processing...")
        response = requests.post(url, headers=headers, files=files, timeout=8)
        
        if response.status_code == 200:
            text = response.json().get('text', '').strip()
            # Enhanced hallucination filtering
            text_lower = text.lower().strip().strip('.').strip(',').strip('।')
            hallucinations = [
                "iris, a professional ai assistant in english",
                "a professional ai assistant in english",
                "iris ek hindi voice assistant",
                "iris hindi voice assistant",
                "you", "", "thank you", "dhanyavad",
                "धन्यवाद", "ok", "okay", "theek hai", "ठीक है"
            ]
            
            if text_lower in hallucinations or len(text_lower) < 2:
                print(f"[Hindi STT] Ignored: '{text}'")
                return None
            
            print(f"[Hindi] Recognized: '{text}'")
            return text
        return None
    except requests.Timeout:
        print("[Hindi STT] Timeout")
        return None
    except Exception as e:
        print(f"[Hindi STT] Error: {e}")
        return None

# Common Hindi command patterns for faster recognition
HINDI_COMMAND_PATTERNS = {
    "volume": ["volume", "वॉल्यूम", "आवाज", "awaz"],
    "badhao": ["badhao", "बढ़ाओ", "बढ़ा", "tez", "तेज"],
    "ghatao": ["ghatao", "घटाओ", "कम", "kam", "धीमा"],
    "whatsapp": ["whatsapp", "व्हाट्सएप", "message", "मैसेज", "bhejo", "भेजो"],
    "open": ["open", "खोलो", "kholo", "start", "chalu", "चालू"],
    "band": ["band", "बंद", "close", "exit", "stop"],
}

def enhance_hindi_recognition(text):
    """Enhance Hindi command recognition"""
    if not text:
        return text
    
    corrections = {
        "bhajo": "bhejo",
        "vadhao": "badhao",
        "khol": "kholo",
        "bandh": "band",
    }
    
    text_lower = text.lower()
    for wrong, correct in corrections.items():
        text_lower = text_lower.replace(wrong, correct)
    
    return text_lower

def listen():
    """Enhanced listen for Hindi"""
    try:
        print("\n" + "="*50)
        print("[Audio] Starting voice recognition...")
        print("[Hindi] सुन रही हूं... बोलिए!")
        print("="*50)

        audio_data = record_audio()

        if audio_data is None:
            print("[Audio] No audio captured - please check your microphone")
            return None

        if len(audio_data) < SAMPLE_RATE * 0.3:
            print(f"[Audio] Audio too short ({len(audio_data)/SAMPLE_RATE:.2f}s) - please speak longer")
            return None

        print("[Audio] Processing speech...")
        print("[Hindi] समझ रही हूं...")

        # Parallel transcription
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(transcribe_with_groq, audio_data)
            try:
                text = future.result(timeout=10)
            except concurrent.futures.TimeoutError:
                print("[Audio] Recognition timeout - please try again")
                print("[Hindi] समय समाप्त")
                return None

        if text:
            text = enhance_hindi_recognition(text)
            print(f"[Audio] Recognized: '{text}'")
            print(f"[Hindi] समझा: '{text}'")
            return text

        print("[Audio] Could not understand speech")
        return None

    except Exception as e:
        print(f"[Audio] ERROR in listen(): {e}")
        import traceback
        traceback.print_exc()
        return None

# --- Bridge and UI Logic ---

class Bridge(QObject):
    modeChanged = pyqtSignal(str)
    messageReceived = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

    @pyqtSlot(str)
    def sendMessage(self, text):
        if not text.strip(): return
        threading.Thread(target=self.process_request, args=(text,), daemon=True).start()

    @pyqtSlot()
    def toggleMic(self):
        threading.Thread(target=self.listening_process, daemon=True).start()

    def process_request(self, text):
        comtypes.CoInitialize()
        self.messageReceived.emit("User", text)
        self.modeChanged.emit("thinking")
        try:
            reply = ask_groq(text)
            self.messageReceived.emit("AI", reply)
            self.modeChanged.emit("speaking")
            speak(reply)
            self.modeChanged.emit("idle")
        except Exception as e:
            self.messageReceived.emit("AI", f"System Error: {e}")
            self.modeChanged.emit("idle")
        finally:
            comtypes.CoUninitialize()

    def listening_process(self):
        comtypes.CoInitialize()
        self.modeChanged.emit("listening")
        try:
            print("\n[Bridge] Starting listening process...")
            text = listen()
            if text and text.strip():
                print(f"[Bridge] Processing: '{text}'")
                self.process_request(text)
            else:
                print("[Bridge] No speech detected or recognized")
                self.modeChanged.emit("idle")
        except Exception as e:
            print(f"[Bridge] ERROR in listening_process: {e}")
            import traceback
            traceback.print_exc()
            self.modeChanged.emit("idle")
        finally:
            comtypes.CoUninitialize()

class IrisWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IRIS PRO - QUANTUM INTERFACE")
        self.setGeometry(100, 100, 1000, 800)
        screen = QApplication.primaryScreen().geometry()
        size = self.geometry()
        self.move((screen.width() - size.width()) // 2, (screen.height() - size.height()) // 2)

        self.browser = QWebEngineView()
        self.channel = QWebChannel()
        self.bridge = Bridge(self)
        self.channel.registerObject("pyBridge", self.bridge)
        self.browser.page().setWebChannel(self.channel)
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        html_path = os.path.join(current_dir, "index.html")
        self.browser.setUrl(QUrl.fromLocalFile(html_path))
        self.setCentralWidget(self.browser)

        self.bridge.modeChanged.connect(self.js_set_mode)
        self.bridge.messageReceived.connect(self.js_add_message)

    def js_set_mode(self, mode):
        self.browser.page().runJavaScript(f"setEyeMode('{mode}')")

    def js_add_message(self, sender, msg):
        safe_msg = msg.replace("'", "\\'").replace('"', '\\"').replace("\n", "<br>")
        self.browser.page().runJavaScript(f"addChatMessage('{sender}', '{safe_msg}')")

def main():
    """Main entry point for IRIS GUI"""
    app = QApplication(sys.argv)
    window = IrisWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
