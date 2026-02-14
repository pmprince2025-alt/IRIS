import os
import sys
import io

# Fix encoding for Windows terminals
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
except:
    pass

import queue
import threading
import time
import json
import requests
import datetime
import numpy as np
import sounddevice as sd
import re

# ================= CONFIGURATION =================
GROQ_API_KEY = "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"
GROQ_MODEL = "llama-3.1-8b-instant" 
GEMINI_API_KEY = "AIzaSyC5QIF69eSqjdRnPCh1_cxH2i2G2vwuYjI"  # Replace with your Gemini API key from https://aistudio.google.com/apikey
VOICE_MODEL_PATH = r"C:\voice_model\en_US-lessac-medium.onnx"
MIC_DEVICE_ID = None  
SAMPLE_RATE = 16000
CHANNELS = 1
audio_queue = queue.Queue()
conversation_history = []
ipc_server = None

# Global callback for chat display (set by UI)
chat_display_callback = None

# WhatsApp automation state
whatsapp_state = {
    "waiting_for": None,  # Can be "contact" or "message"
    "contact_name": None,
    "contact_number": None
}

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.overlay_ipc import OverlayIPCServer
from src.whatsapp_automation import CONTACTS, open_whatsapp, search_contact, type_and_send_message
from brains import get_search_brain
from brains import get_user_data_brain, UserData
from src.ultra_tts import get_tts

# Initialize Search Brain, User Data Brain, and TTS
search_brain = get_search_brain(GROQ_API_KEY, GROQ_MODEL)
user_data_brain = get_user_data_brain(GROQ_API_KEY, GROQ_MODEL)
tts_engine = get_tts()

def set_chat_display_callback(callback):
    """Set the global callback function for displaying chat messages in UI"""
    global chat_display_callback
    chat_display_callback = callback
    print(f"[Assistant] Chat display callback set: {callback is not None}")

def init_ipc_server():
    global ipc_server
    if ipc_server is None:
        print("[Assistant] Creating new IPC server...")
        ipc_server = OverlayIPCServer()
        print(f"[Assistant] IPC server created: {ipc_server}")
    else:
        print("[Assistant] IPC server already exists")

def broadcast_state(state):
    print(f"[Assistant] broadcast_state: {state}")
    if ipc_server:
        ipc_server.broadcast({"type": "state_update", "state": state})

def broadcast_mic_status(enabled):
    print(f"[Assistant] Broadcasting mic_status: {enabled}")
    if ipc_server:
        ipc_server.broadcast({"type": "mic_status", "enabled": enabled})
    else:
        print("[Assistant] Cannot broadcast - ipc_server is None")

def broadcast_camera_status(enabled):
    print(f"[Assistant] Broadcasting camera_status: {enabled}")
    if ipc_server:
        ipc_server.broadcast({"type": "camera_status", "enabled": enabled})
    else:
        print("[Assistant] Cannot broadcast - ipc_server is None")

def broadcast_visibility(visible):
    print(f"[Assistant] broadcast_visibility: {visible}")
    if ipc_server:
        ipc_server.broadcast({"type": "visibility", "visible": visible})
# =================================================

def get_volume_interface():
    try:
        from comtypes import CLSCTX_ALL, CoCreateInstance
        from pycaw.pycaw import IAudioEndpointVolume, IMMDeviceEnumerator, EDataFlow, ERole
        from ctypes import cast, POINTER
        
        enumerator = CoCreateInstance(
            IMMDeviceEnumerator._iid_,
            IMMDeviceEnumerator,
            CLSCTX_ALL
        )
        device = enumerator.GetDefaultAudioEndpoint(EDataFlow.eRender, ERole.eMultimedia)
        interface = device.Activate(
            IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))
    except: return None

def set_volume(level):
    try:
        volume = get_volume_interface()
        if not volume: return "वॉल्यूम नियंत्रण उपलब्ध नहीं है।"
        scalar = max(0.0, min(1.0, level / 100.0))
        volume.SetMasterVolumeLevelScalar(scalar, None)
        return f"वॉल्यूम {level}% पर सेट कर दिया गया है"
    except Exception as e:
        return f"वॉल्यूम सेट करने में त्रुटि: {e}"

def change_volume(change):
    try:
        volume = get_volume_interface()
        if not volume: return "वॉल्यूम नियंत्रण उपलब्ध नहीं है।"
        current = volume.GetMasterVolumeLevelScalar()
        new_level = max(0.0, min(1.0, current + (change / 100.0)))
        volume.SetMasterVolumeLevelScalar(new_level, None)
        return f"वॉल्यूम बदलकर {int(new_level*100)}% कर दिया गया है"
    except Exception as e:
        return f"वॉल्यूम बदलने में त्रुटि: {e}"

def set_brightness(level):
    try:
        import screen_brightness_control as sbc
        sbc.set_brightness(level)
        return f"चमक {level}% पर सेट कर दी गई है"
    except Exception as e:
        return f"Error setting brightness: {e}"

def _fetch_image_for_slide(keyword, width=1280, height=720):
    """Fetch a relevant image from Unsplash for the given keyword. Returns BytesIO or None."""
    import io
    try:
        # Use Unsplash Source API (no key needed, returns a random relevant image)
        url = f"https://source.unsplash.com/{width}x{height}/?{keyword.replace(' ', ',')}"
        resp = requests.get(url, timeout=10, allow_redirects=True)
        if resp.status_code == 200 and len(resp.content) > 5000:
            return io.BytesIO(resp.content)
    except Exception as e:
        print(f"[PPT Image] Unsplash failed for '{keyword}': {e}")
    
    # Fallback: try Picsum (random quality photo)
    try:
        url = f"https://picsum.photos/{width}/{height}"
        resp = requests.get(url, timeout=8, allow_redirects=True)
        if resp.status_code == 200 and len(resp.content) > 5000:
            return io.BytesIO(resp.content)
    except Exception as e:
        print(f"[PPT Image] Picsum fallback also failed: {e}")
    
    return None

def _create_file_internal(file_type, filename, info=""):
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if not filename.endswith(('.xlsx', '.pptx', '.docx')):
        ext = '.xlsx' if file_type == 'excel' else '.pptx' if file_type == 'ppt' else '.docx'
        filename += ext
    path = os.path.join(desktop, filename)
    
    try:
        if file_type == 'excel':
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Iris Sheet"
            ws["A1"] = "IRIS GENERATED DATA"
            lines = info.split('\n')
            for i, line in enumerate(lines[:20]):
                ws.cell(row=i+2, column=1, value=line)
            wb.save(path)
        elif file_type == 'ppt':
            import re
            import io
            from pptx import Presentation
            from pptx.util import Inches, Pt, Emu
            from pptx.dml.color import RGBColor
            from pptx.enum.shapes import MSO_SHAPE
            from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
            
            prs = Presentation()
            # Set widescreen 16:9
            prs.slide_width = Inches(13.333)
            prs.slide_height = Inches(7.5)
            
            info_clean = info.replace('**', '')
            
            # Check if we have any content to work with
            if not info_clean or len(info_clean.strip()) < 10:
                print(f"[PPT] Warning: Content too short or empty, creating basic presentation")
                # Create at least a title slide
                info_clean = f"{filename.replace('.pptx', '')}\nNo content provided\n[SLIDE_BREAK]\nSlide 1\nNo detailed content available"
            
            slides_data = re.split(r'\[SLIDE_BREAK\]|\|\||Slide\s*\d+[:|]*|Title\s*\d+[:|]*', info_clean, flags=re.IGNORECASE)
            
            # Filter out empty slides
            slides_data = [s.strip() for s in slides_data if s.strip() and len(s.strip()) >= 3]
            
            # If still no valid slides, create a basic one
            if not slides_data:
                slides_data = [f"{filename.replace('.pptx', '')}\nGenerated by IRIS AI"]
            
            print(f"[PPT] Creating {len(slides_data)} slides")
            
            # Professional color palette
            BG_DARK = RGBColor(15, 15, 25)
            ACCENT_BLUE = RGBColor(0, 150, 255)
            ACCENT_CYAN = RGBColor(0, 210, 255)
            WHITE = RGBColor(255, 255, 255)
            LIGHT_GRAY = RGBColor(200, 200, 210)
            DARK_OVERLAY = RGBColor(10, 10, 20)

            slide_index = 0
            for i, s_data in enumerate(slides_data):
                s_content = s_data.strip()
                if not s_content or len(s_content) < 5: continue
                
                # Extract image keyword if present: [IMAGE: keyword]
                image_keyword = None
                img_match = re.search(r'\[IMAGE:\s*(.+?)\]', s_content, re.IGNORECASE)
                if img_match:
                    image_keyword = img_match.group(1).strip()
                    s_content = re.sub(r'\[IMAGE:\s*.+?\]', '', s_content).strip()
                
                # Use blank layout for full control
                slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank layout
                
                # === BACKGROUND: Dark solid fill ===
                bg = slide.background
                fill = bg.fill
                fill.solid()
                fill.fore_color.rgb = BG_DARK
                
                # === FETCH AND ADD IMAGE ===
                has_image = False
                if image_keyword:
                    print(f"[PPT] Fetching image for slide {slide_index+1}: '{image_keyword}'")
                    img_data = _fetch_image_for_slide(image_keyword)
                    if img_data:
                        try:
                            if slide_index == 0:
                                # Title slide: full-bleed background image
                                pic = slide.shapes.add_picture(
                                    img_data, 0, 0,
                                    prs.slide_width, prs.slide_height
                                )
                                # Send image to back
                                sp = pic._element
                                slide.shapes._spTree.remove(sp)
                                slide.shapes._spTree.insert(2, sp)
                                
                                # Add dark gradient overlay for text readability
                                overlay = slide.shapes.add_shape(
                                    MSO_SHAPE.RECTANGLE, 0, 0,
                                    prs.slide_width, prs.slide_height
                                )
                                overlay.fill.solid()
                                overlay.fill.fore_color.rgb = RGBColor(0, 0, 0)
                                overlay.fill.fore_color.brightness = -0.4
                                # Set transparency via XML
                                from lxml import etree
                                spPr = overlay._element.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}solidFill')
                                if spPr is not None:
                                    srgb = spPr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr')
                                    if srgb is not None:
                                        alpha = etree.SubElement(srgb, '{http://schemas.openxmlformats.org/drawingml/2006/main}alpha')
                                        alpha.set('val', '55000')  # 55% opacity
                                overlay.line.fill.background()
                            else:
                                # Content slides: image on right half
                                img_left = prs.slide_width // 2 + Inches(0.3)
                                img_top = Inches(1.2)
                                img_width = prs.slide_width // 2 - Inches(0.8)
                                img_height = Inches(5.0)
                                pic = slide.shapes.add_picture(
                                    img_data,
                                    img_left, img_top,
                                    img_width, img_height
                                )
                                # Round corners effect via outline
                                pic.line.color.rgb = RGBColor(30, 30, 50)
                                pic.line.width = Pt(2)
                            has_image = True
                        except Exception as e:
                            print(f"[PPT] Image insert error: {e}")
                
                # === PARSE TITLE AND CONTENT ===
                if '|' in s_content:
                    parts = s_content.split('|', 1)
                    title_text, raw_content = parts[0], parts[1]
                else:
                    parts = s_content.split('\n', 1)
                    title_text = parts[0] if parts else "Overview"
                    raw_content = parts[1] if len(parts) > 1 else ""

                def clean_text(t):
                    t = re.sub(r'Slide:|Title:|Subtitle:|Bullet Points:|Background Color:|Text Color:', '', t, flags=re.IGNORECASE)
                    return t.strip().strip(':').strip('|').strip()

                final_title = clean_text(title_text)
                final_content = clean_text(raw_content)
                
                # === ADD ACCENT BAR ===
                try:
                    accent_bar = slide.shapes.add_shape(
                        MSO_SHAPE.RECTANGLE,
                        Inches(0.5), Inches(0.4),
                        Inches(0.08), Inches(0.6)
                    )
                    accent_bar.fill.solid()
                    accent_bar.fill.fore_color.rgb = ACCENT_CYAN
                    accent_bar.line.fill.background()
                except: pass
                
                # === ADD BOTTOM ACCENT LINE ===
                try:
                    bottom_line = slide.shapes.add_shape(
                        MSO_SHAPE.RECTANGLE,
                        0, prs.slide_height - Inches(0.08),
                        prs.slide_width, Inches(0.08)
                    )
                    bottom_line.fill.solid()
                    bottom_line.fill.fore_color.rgb = ACCENT_BLUE
                    bottom_line.line.fill.background()
                except: pass

                # === TITLE ===
                if slide_index == 0:
                    # Title slide: centered large text
                    title_box = slide.shapes.add_textbox(
                        Inches(1.0), Inches(2.0),
                        Inches(11.0), Inches(2.0)
                    )
                    tf = title_box.text_frame
                    tf.word_wrap = True
                    p = tf.paragraphs[0]
                    p.text = final_title if final_title else "Presentation"
                    p.font.color.rgb = WHITE
                    p.font.bold = True
                    p.font.size = Pt(48)
                    p.alignment = PP_ALIGN.CENTER
                    
                    # Subtitle line
                    if final_content:
                        subtitle_box = slide.shapes.add_textbox(
                            Inches(2.0), Inches(4.2),
                            Inches(9.0), Inches(1.0)
                        )
                        stf = subtitle_box.text_frame
                        stf.word_wrap = True
                        sp = stf.paragraphs[0]
                        first_line = final_content.split('\n')[0].strip().strip('-').strip('*').strip()
                        sp.text = first_line
                        sp.font.color.rgb = LIGHT_GRAY
                        sp.font.size = Pt(22)
                        sp.alignment = PP_ALIGN.CENTER
                    
                    # "Created by IRIS AI" footer
                    footer_box = slide.shapes.add_textbox(
                        Inches(4.0), Inches(6.5),
                        Inches(5.0), Inches(0.5)
                    )
                    ftf = footer_box.text_frame
                    fp = ftf.paragraphs[0]
                    fp.text = "Created by IRIS AI"
                    fp.font.color.rgb = ACCENT_CYAN
                    fp.font.size = Pt(12)
                    fp.font.italic = True
                    fp.alignment = PP_ALIGN.CENTER
                else:
                    # Content slides
                    # Determine text width based on whether image present
                    text_width = Inches(5.5) if has_image else Inches(11.5)
                    
                    # Title
                    title_box = slide.shapes.add_textbox(
                        Inches(0.8), Inches(0.35),
                        text_width, Inches(0.8)
                    )
                    tf = title_box.text_frame
                    tf.word_wrap = True
                    p = tf.paragraphs[0]
                    p.text = final_title if final_title else "Information"
                    p.font.color.rgb = WHITE
                    p.font.bold = True
                    p.font.size = Pt(34)
                    
                    # Body content
                    if final_content:
                        body_box = slide.shapes.add_textbox(
                            Inches(0.8), Inches(1.5),
                            text_width, Inches(5.3)
                        )
                        btf = body_box.text_frame
                        btf.word_wrap = True
                        
                        lines = [l.strip().strip('-').strip('*').strip() for l in final_content.split('\n') if l.strip()]
                        
                        first = True
                        for line in lines:
                            if "COMMAND:" in line.upper() or "SLIDE_BREAK" in line.upper(): 
                                continue
                            if not line or len(line) < 2:
                                continue
                            
                            if first:
                                p = btf.paragraphs[0]
                                first = False
                            else:
                                p = btf.add_paragraph()
                            
                            # Add bullet indicator
                            p.text = f"▸  {line}"
                            p.font.color.rgb = LIGHT_GRAY
                            p.font.size = Pt(18)
                            p.space_after = Pt(10)
                    
                    # Slide number
                    num_box = slide.shapes.add_textbox(
                        prs.slide_width - Inches(1.0), prs.slide_height - Inches(0.5),
                        Inches(0.6), Inches(0.3)
                    )
                    ntf = num_box.text_frame
                    np_para = ntf.paragraphs[0]
                    np_para.text = str(slide_index + 1)
                    np_para.font.color.rgb = ACCENT_CYAN
                    np_para.font.size = Pt(11)
                    np_para.alignment = PP_ALIGN.RIGHT
                
                slide_index += 1
            
            # Save the presentation
            try:
                prs.save(path)
                # Verify file was created and has content
                if os.path.exists(path):
                    file_size = os.path.getsize(path)
                    print(f"[PPT] Saved {slide_index} slides to {path} (Size: {file_size} bytes)")
                    if file_size < 1000:
                        print(f"[PPT] Warning: File size is very small ({file_size} bytes), may be corrupted")
                else:
                    print(f"[PPT] Error: File was not created at {path}")
                    return f"Error: PowerPoint file was not created"
            except Exception as save_error:
                print(f"[PPT] Error saving file: {save_error}")
                return f"Error saving PowerPoint: {save_error}"
        elif file_type == 'doc':
            from docx import Document
            doc = Document()
            doc.add_heading(filename.split('.')[0], 0)
            doc.add_paragraph(info)
            doc.add_paragraph("\n-- Generated by Iris AI")
            doc.save(path)
        return f"{filename} has been created successfully on your Desktop."
    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"File creation error: {e}"

def control_system(command):
    cmd = command.lower()
    if "volume" in cmd:
        if "mute" in cmd:
            try:
                volume = get_volume_interface()
                volume.SetMute(1, None)
                return "सिस्टम म्यूट कर दिया गया है"
            except: return "म्यूट करने में असमर्थ"
        elif "unmute" in cmd:
            try:
                volume = get_volume_interface()
                volume.SetMute(0, None)
                return "सिस्टम अनम्यूट कर दिया गया है"
            except: return "अनम्यूट करने में असमर्थ"
        elif "set" in cmd and any(c.isdigit() for c in cmd):
            import re
            num = int(re.search(r'\d+', cmd).group())
            return set_volume(num)
        elif "up" in cmd or "increase" in cmd:
            return change_volume(10)
        elif "down" in cmd or "decrease" in cmd:
            return change_volume(-10)
            
    elif "eye brightness" in cmd or ("brightness" in cmd and "eye" in cmd):
        # Eye UI brightness control
        import re
        if "set" in cmd and any(c.isdigit() for c in cmd):
            num = int(re.search(r'\d+', cmd).group())
            return f"EYE_BRIGHTNESS_SIGNAL:set|{num / 100.0}"
        elif "up" in cmd or "increase" in cmd:
            return "EYE_BRIGHTNESS_SIGNAL:adjust|0.3"
        elif "down" in cmd or "decrease" in cmd:
            return "EYE_BRIGHTNESS_SIGNAL:adjust|-0.3"
        else:
            return "EYE_BRIGHTNESS_SIGNAL:get"
            
    elif "brightness" in cmd:
        import screen_brightness_control as sbc
        if "set" in cmd and any(c.isdigit() for c in cmd):
            import re
            num = int(re.search(r'\d+', cmd).group())
            return set_brightness(num)
        elif "up" in cmd or "increase" in cmd:
            return set_brightness(min(100, sbc.get_brightness()[0] + 10))
        elif "down" in cmd or "decrease" in cmd:
            return set_brightness(max(0, sbc.get_brightness()[0] - 10))

    elif any(k in cmd for k in ["create", "generate", "make a sheet", "make a slide", "make a document"]):
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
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
        
        import webbrowser
        from AppOpener import open as open_app
        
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
        if results:
            return f"Opening: {', '.join(results)}"

    elif "shutdown" in cmd or "band" in cmd or "बंद" in cmd:
        os.system("shutdown /s /t 5")
        return "सिस्टम 5 सेकंड में बंद हो रहा है"
    elif "restart" in cmd or "ristrart" in cmd:
        os.system("shutdown /r /t 5")
        return "सिस्टम 5 सेकंड में रीस्टार्ट हो रहा है"
    elif "logout" in cmd or "log out" in cmd or "sign out" in cmd:
        os.system("shutdown /l")
        return "लॉगआउट किया जा रहा है"
    
    elif "send a message" in cmd or "send message" in cmd or "whatsapp" in cmd or "मैसेज भेजो" in cmd or "मैसेज" in cmd:
        # Extract contact name from command
        contact_name = None
        words = cmd.split()
        
        # Look for "to" followed by contact name
        for i, word in enumerate(words):
            if word in ["to", "for"] and i + 1 < len(words):
                contact_name = words[i + 1].replace("?", "").replace(".", "").strip()
                break
        
        # If no "to" found, look for contact after "send message" or "whatsapp"
        if not contact_name:
            for i, word in enumerate(words):
                if word in ["message", "whatsapp"] and i + 2 < len(words):
                    potential_contact = words[i + 2].replace("?", "").replace(".", "").strip()
                    if potential_contact not in ["to", "for", "a", "an"]:
                        contact_name = potential_contact
                        break
        
        if contact_name:
            # Check if it's a saved contact or phone number
            contact_lower = contact_name.lower()
            if contact_lower in CONTACTS:
                return f"WHATSAPP_SIGNAL:init|{contact_name}|{CONTACTS[contact_lower]}"
            else:
                # Try to extract phone number from command
                import re
                phone_match = re.search(r'\d{10,}', cmd.replace(" ", ""))
                if phone_match:
                    return f"WHATSAPP_SIGNAL:init|{contact_name}|{phone_match.group()}"
                else:
                    return f"WHATSAPP_SIGNAL:init|{contact_name}|unknown"
        else:
            return "WHATSAPP_SIGNAL:ask_contact"
        
    return None

def audio_callback(indata, frames, time, status):
    if status:
        print(status, file=sys.stderr)
    audio_queue.put(indata.copy())

def web_search(query):
    """Enhanced web search using SearchBrain with Groq summarization"""
    global search_brain
    try:
        if search_brain is None:
            search_brain = get_search_brain(GROQ_API_KEY, GROQ_MODEL)
        
        # Use search brain for intelligent search + summarization
        results, summary = search_brain.search(query, max_results=5)
        
        if results:
            # Format results with sources
            sources_text = " | ".join([f"{i+1}. {r.source}" for i, r in enumerate(results[:3])])
            return f"{summary}\n\n(Sources: {sources_text})"
        else:
            return "कोई जानकारी नहीं मिली। मैं सामान्य ज्ञान के आधार पर जवाब दे रही हूं।"
            
    except Exception as e:
        print(f"[Web Search] Error: {e}")
        return f"Search error: {e}"

def analyze_image_with_gemini(image_array):
    """Use Google Gemini's vision capabilities to analyze what's in the image"""
    try:
        from PIL import Image
        import google.generativeai as genai
        
        genai.configure(api_key=GEMINI_API_KEY)
        
        # Convert numpy array to PIL Image
        if len(image_array.shape) == 3:
            rgb_image = image_array[:, :, ::-1]  # BGR to RGB
        else:
            rgb_image = image_array
        
        pil_image = Image.fromarray(rgb_image)
        pil_image.thumbnail((640, 480), Image.Resampling.LANCZOS)
        
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        prompt = """Analyze this image and identify ALL visible objects, people, and items.
Be specific and detailed. For each object:
1. Name what it is clearly
2. Describe its appearance/position if relevant
3. Mention quantity if multiple similar objects
4. Be concise but thorough

Format your response as a clear list of detected items."""

        response = model.generate_content(
            [prompt, pil_image],
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,
                max_output_tokens=300,
            )
        )
        
        analysis = response.text.strip()
        print(f"[Gemini] Analysis: {analysis[:100]}...")
        return analysis
        
    except Exception as e:
        print(f"[Gemini] Vision analysis error: {e}")
        return "Analysis failed"


def capture_and_analyze_vision():
    """Capture a single frame from camera, detect objects, extract text, and analyze with AI"""
    try:
        import cv2
        from object_detector import detector
        
        print("[Vision] Capturing frame for analysis...")
        
        # Open camera
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("[Vision] Cannot open camera")
            return None
        
        # Capture one frame
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            print("[Vision] Failed to capture frame")
            return None
        
        print("[Vision] Frame captured, analyzing...")
        
        # Ensure detector is loaded
        if not detector.is_loaded:
            detector.load_model()
        
        # Get object detection with OCR
        result = detector.detect_with_ai_analysis(frame)
        
        if result:
            # Get OCR text
            ocr_text = result.get('ocr_text', '')
            
            # Get AI analysis
            analysis = get_ai_vision_detection(frame)
            
            # Build response
            if result['detections']:
                object_list = ', '.join(result['object_list'])
                response = f"I can see: {object_list}. "
                
                if ocr_text:
                    response += f"Text found: {ocr_text}. "
                
                # Include AI analysis
                if analysis.get('raw_analysis'):
                    ai_text = analysis['raw_analysis']
                    lines = [l.strip() for l in ai_text.split('\n') if l.strip() and len(l) > 10]
                    if lines:
                        response += f"AI: {lines[0][:150]}"
            else:
                if ocr_text:
                    response = f"I see text: {ocr_text}"
                else:
                    response = "I don't see any recognizable objects."
            
            print(f"[Vision] Analysis: {response[:100]}...")
            return response
        
        return "I couldn't analyze the image properly."
        
    except Exception as e:
        print(f"[Vision] Error: {e}")
        import traceback
        traceback.print_exc()
        return "Sorry, I had trouble accessing the camera."

def get_ai_vision_detection(frame):
    """Get AI-powered object detection using local YOLO + optional Gemini Vision API"""
    try:
        import cv2
        
        # FIRST: Run local YOLO detection (fast, free, always available)
        from object_detector import detector
        if not detector.is_loaded:
            detector.load_model()
        
        detections, yolo_summary = detector.detect_objects(frame)
        
        # Generate object list from YOLO detections
        objects = []
        for d in detections:
            class_name = d.get('class_name', 'unknown')
            confidence = d.get('confidence', 0)
            obj_str = f"{class_name} ({confidence:.0%})"
            objects.append(obj_str)
        
        # Count humans from detections
        human_count = sum(1 for d in detections if d.get('class_name') in ['person', 'human'])
        
        # Generate summary from YOLO
        if detections:
            object_counts = {}
            for d in detections:
                name = d.get('class_name', 'unknown')
                object_counts[name] = object_counts.get(name, 0) + 1
            
            parts = []
            for name, count in object_counts.items():
                if count == 1:
                    parts.append(f"a {name}")
                else:
                    parts.append(f"{count} {name}s")
            
            if len(parts) == 1:
                summary = f"I see {parts[0]}"
            elif len(parts) == 2:
                summary = f"I see {parts[0]} and {parts[1]}"
            else:
                summary = f"I see {parts[0]}, {parts[1]}, and {len(parts)-2} other objects"
        else:
            summary = "No objects detected"
        
        # SECOND: Try Gemini API for richer analysis (optional enhancement)
        ai_analysis = ""
        gemini_available = False
        try:
            import io
            import base64
            from PIL import Image
            import google.generativeai as genai
            
            # Configure Gemini
            genai.configure(api_key=GEMINI_API_KEY)
            
            # Convert frame to PIL Image
            if len(frame.shape) == 3:
                rgb_frame = frame[:, :, ::-1]  # BGR to RGB
            else:
                rgb_frame = frame
            
            pil_image = Image.fromarray(rgb_frame)
            pil_image.thumbnail((640, 480), Image.Resampling.LANCZOS)
            
            # Use Gemini 2.0 Flash for vision analysis
            model = genai.GenerativeModel("gemini-2.0-flash")
            
            prompt = """Analyze this image and describe what you see. Focus on:
1. Main objects and people visible
2. Any text in the image
3. The overall scene/context

Be concise, max 100 words."""
            
            response = model.generate_content(
                [prompt, pil_image],
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=200,
                )
            )
            
            ai_analysis = response.text.strip()
            gemini_available = True
            print(f"[Gemini Vision] Analysis: {ai_analysis[:100]}...")
            
            # Update summary with Gemini insight if available
            if ai_analysis and not yolo_summary.startswith("No objects"):
                summary = f"{summary}. {ai_analysis[:100]}"
            elif ai_analysis:
                summary = ai_analysis[:100]
                
        except Exception as gemini_error:
            print(f"[Gemini Vision] Gemini API unavailable: {gemini_error}")
            print("[Gemini Vision] Using local YOLO detection only")
        
        return {
            'summary': summary,
            'raw_analysis': ai_analysis,
            'objects': objects,
            'detections': detections,
            'human_count': human_count,
            'gemini_available': gemini_available
        }
        
    except Exception as e:
        print(f"[Vision Detection] Error: {e}")
        import traceback
        traceback.print_exc()
        
        # Final fallback: try just YOLO detection
        try:
            from object_detector import detector
            if not detector.is_loaded:
                detector.load_model()
            detections, summary = detector.detect_objects(frame)
            return {
                'summary': summary,
                'raw_analysis': str(e),
                'objects': [d.get('class_name', 'unknown') for d in detections],
                'detections': detections,
                'human_count': 0,
                'gemini_available': False
            }
        except:
            return {
                'summary': "Detection system adjusting...",
                'raw_analysis': str(e),
                'objects': [],
                'detections': [],
                'human_count': 0,
                'gemini_available': False
            }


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

def speak(text, use_filler=True, chat_callback=None):
    """
    Ultra-fast TTS using streaming generation and caching.
    Target: <0.5s latency from text to first audio
    """
    if not text:
        return
    
    print(f"AI: {text}")
    # Notify chat callback if provided (for UI display)
    # Use provided callback or global callback
    callback = chat_callback or chat_display_callback
    if callback:
        try:
            callback(text)
        except Exception as e:
            print(f"[Speak] Chat callback error: {e}")
    broadcast_state("speaking")
    
    try:
        # Use global tts_engine initialized at module load
        global tts_engine
        if tts_engine is None:
            from src.ultra_tts import get_tts
            tts_engine = get_tts()
        
        # Ultra-fast speech with sub-0.5s target
        tts_engine.speak(text, use_filler=use_filler)
        
    except Exception as e:
        print(f"[Speak] Error: {e}")
    finally:
        broadcast_state("idle")

def ask_groq(text):
    """Sub-1s Latency: Heuristic intent detection + single API call."""
    if not GROQ_API_KEY or GROQ_API_KEY == "YOUR_GROQ_API_KEY":
        return "कृपया GROQ_API_KEY सेट करें।"

    text_low = text.lower()
    
    context = ""
    is_creation = any(k in text_low for k in ["create", "generate", "sheet", "ppt", "document", "powerpoint"])
    is_system = any(k in text_low for k in ["volume", "brightness", "mute", "unmute", "open", "launch", "close", "restart", "shutdown", "desktop", "folder"])
    
    # Use search brain for intelligent search detection
    global search_brain
    if search_brain is None:
        search_brain = get_search_brain(GROQ_API_KEY, GROQ_MODEL)
    is_search = search_brain.is_search_query(text)
    
    is_whatsapp = any(k in text_low for k in ["send a message", "send message", "whatsapp", "message to"])
    
    system_prompt = "You are IRIS, a Hindi voice assistant. CRITICAL: You MUST always respond in Hindi language only. You understand Hindi, English, Hinglish, and other languages, but ALWAYS reply in pure Hindi (Devanagari script). Be helpful, friendly, and natural in Hindi. Short responses (15-20 words max)."
    
    # Check for vision-related commands - use the new YOLOv8n system
    from voice_vision_system import is_vision_query, process_voice_command
    
    is_vision_command = is_vision_query(text)
    
    if is_creation or is_system or is_whatsapp:
        broadcast_state("processing")
        result = control_system(text)
        if result:
            if result.startswith("READ_FOLDER_CONTENT:"):
                context = f"\n\nLocal File Data:\n{result.replace('READ_FOLDER_CONTENT:', '')}"
            elif result.startswith("CREATE_FILE_SIGNAL:"):
                system_prompt = """You are IRIS, a world-class Professional Presentation Designer. CRITICAL RULES:
1. You MUST respond ONLY in English.
2. Create 5-8 high-quality slides with rich, detailed content.
3. Format MUST be exactly: COMMAND:CREATION|ppt|FILENAME|CONTENT
   Where CONTENT contains slides separated by [SLIDE_BREAK]
   Each slide format: Slide Title|Bullet point 1|Bullet point 2|Bullet point 3 [SLIDE_BREAK] Next Slide Title|...
4. Use ONLY [SLIDE_BREAK] to separate slides - nothing else.
5. For at least 2 slides, add [IMAGE: keyword] tag with a 1-3 word image keyword.
6. Make content professional, insightful, and detailed (300-500 words total across all slides).
7. First slide must be the title slide with a compelling subtitle.
8. Use clear, concise bullet points for body slides.
9. DO NOT use Hindi. All text must be in English.
10. EXAMPLE RESPONSE: COMMAND:CREATION|ppt|AI_Introduction|Introduction to AI|Transforming the world through intelligent systems|Machine learning basics [SLIDE_BREAK] Applications|Healthcare diagnostics|Autonomous vehicles|Natural language processing [IMAGE: robot]"""
                sig, data = result.split(":")
                f_type, f_name = data.split("|")
                context = f"\n\nCOMMAND: CREATE_FILE | TYPE: {f_type} | NAME: {f_name}"
            elif result.startswith("WHATSAPP_SIGNAL:"):
                # Handle WhatsApp multi-step process
                global whatsapp_state
                parts = result.split(":")[1].split("|")
                action = parts[0]
                
                if action == "init":
                    contact_name = parts[1]
                    contact_number = parts[2] if len(parts) > 2 else "unknown"
                    
                    if contact_number == "unknown":
                        whatsapp_state["waiting_for"] = "contact"
                        whatsapp_state["contact_name"] = contact_name
                        return f"मेरे पास {contact_name} का फोन नंबर नहीं है। कृपया फोन नंबर बताएं।"
                    else:
                        # Open WhatsApp and search for contact
                        speak(f"{contact_name} को मैसेज भेजने के लिए व्हाट्सएप खोल रही हूं...")
                        open_whatsapp()
                        time.sleep(3)
                        search_contact(contact_name)
                        whatsapp_state["waiting_for"] = "message"
                        whatsapp_state["contact_name"] = contact_name
                        whatsapp_state["contact_number"] = contact_number
                        return f"{contact_name} को क्या मैसेज भेजना चाहते हैं?"
                
                elif action == "ask_contact":
                    whatsapp_state["waiting_for"] = "contact"
                    return "किसे मैसेज भेजना चाहते हैं? कृपया संपर्क नाम या फोन नंबर बताएं।"
            else:
                return result

    if is_search:
        # Extract clean search query using search brain
        query = search_brain.extract_search_query(text)
        print(f"[Assistant] Search query extracted: {query}")
        search_result = web_search(query)
        context = f"\n\n[Search Results]\n{search_result}"

    # ===== USER DATA DATABASE HANDLING =====
    # Detect user data queries
    global user_data_brain
    
    # Patterns for storing/remembering data
    remember_patterns = ["remember", "store", "save this", "note this", "भूलो मत", "याद रखो", "सेव करो"]
    # Patterns for querying/recalling data
    recall_patterns = ["what do you know", "what do i know", "tell me about", "recall", "remember", "my data", "मेरे बारे में", "मुझे बताओ"]
    
    is_remembering = any(pattern in text_low for pattern in remember_patterns)
    is_recalling = any(pattern in text_low for pattern in recall_patterns)
    
    # Handle storing/remembering data
    if is_remembering and not is_system and not is_creation:
        broadcast_state("processing")
        # Extract content to remember
        content_to_store = text
        title = "User Note"
        
        # Try to extract title and content (re is imported at module level)
        title_match = re.search(r'(?:remember|store|save|note)\s+(?:this\s+)?["\']([^"\']+)["\']', text_lower)
        if title_match:
            title = title_match.group(1)
            # Get content after the quoted text or use the whole text
            remaining = text_lower.split(title_match.group(0), 1)
            if len(remaining) > 1:
                content_to_store = remaining[1].strip()
        else:
            # Use first few words as title
            words = text.split()[:5]
            title = " ".join(words)
            content_to_store = text
        
        # Detect category
        category = "general"
        if "password" in text_lower or "pass" in text_lower:
            category = "passwords"
        elif "email" in text_lower or "mail" in text_lower:
            category = "contacts"
        elif "meeting" in text_lower or "appointment" in text_low:
            category = "calendar"
        elif "project" in text_low or "work" in text_low:
            category = "work"
        
        # Add to database
        data_id = user_data_brain.add_user_data(
            title=title,
            content=content_to_store,
            category=category,
            tags=[]
        )
        
        print(f"[Assistant] Stored data: ID={data_id}, Title={title}")
        
        # Get stats
        stats = user_data_brain.get_database_stats()
        return f"{title} याद कर लिया गया! (ID: {data_id})। अभी तक आपने {stats['total_entries']} जानकारी स्टोर की है।"
    
    # Handle recalling/querying user data
    if is_recalling and not is_system and not is_search:
        broadcast_state("processing")
        
        # Extract query
        query = text
        for pattern in recall_patterns:
            query = re.sub(pattern, '', query, flags=re.IGNORECASE).strip()
        
        if not query:
            # Show all data
            all_data = user_data_brain.get_all_data()
            if not all_data:
                return "आपके डेटाबेस में अभी कोई जानकारी नहीं है। कुछ याद करने के लिए 'याद रखो' कहें।"
            
            stats = user_data_brain.get_database_stats()
            categories = user_data_brain.user_db.get_categories()
            
            response = f"आपके डेटाबेस में {stats['total_entries']} entries हैं। Categories: {', '.join(categories)}"
            
            # List recent entries
            recent = all_data[:5]
            if recent:
                response += "\n\nहाल की entries:"
                for data in recent:
                    response += f"\n• {data.title} ({data.category})"
            
            return response
        
        # Search for relevant data and answer
        relevant_data = user_data_brain.find_relevant_data(query, max_results=5)
        
        if not relevant_data:
            return f"'{query}' के बारे में आपके डेटाबेस में कोई जानकारी नहीं मिली। कुछ याद करने के लिए 'याद रखो' कहें।"
        
        # Use AI to answer based on user data
        answer = user_data_brain.answer_question(query, relevant_data)
        
        print(f"[Assistant] Found {len(relevant_data)} relevant entries for query: {query}")
        
        return answer
    # ===== END USER DATA DATABASE HANDLING =====

    # Handle vision command - capture frame and analyze using YOLOv8n
    if is_vision_command:
        broadcast_state("processing")
        print("[Assistant] Vision command detected, initializing vision system...")
        
        # Process the vision command
        vision_result = process_voice_command(text)
        
        if vision_result and vision_result.get('success'):
            return vision_result['response']
        else:
            error_msg = vision_result.get('response', 'I cannot access the camera right now.') if vision_result else "Vision system error."
            return error_msg

    url = "https://api.groq.com/openai/v1/chat/completions"
    global conversation_history
    history_window = conversation_history[-8:]
    messages = [{"role": "system", "content": f"{system_prompt}{context}"}]
    messages.extend(history_window)
    messages.append({"role": "user", "content": text})
    
    broadcast_state("processing")

    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": 0.0
    }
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
                        print(f"[DEBUG] Creation command parts: {parts}")
                        if len(parts) >= 4:
                            f_type = parts[1].strip()
                            f_name = parts[2].strip()
                            f_info = "|".join(parts[3:]).strip()
                            print(f"[DEBUG] Creating {f_type} file: {f_name}")
                            exec_status = _create_file_internal(f_type, f_name, f_info)
                            final_msg = f"{exec_status} (Auto-formatted)"
                        else:
                            # Fallback: try to extract from different format
                            print(f"[DEBUG] Not enough parts, trying alternative parsing")
                            # Look for pattern like "COMMAND:CREATION|ppt|filename|content"
                            match = re.search(r'COMMAND:CREATION\|(\w+)\|([^|]+)\|(.+)', clean_reply, re.DOTALL)
                            if match:
                                f_type = match.group(1).strip()
                                f_name = match.group(2).strip()
                                f_info = match.group(3).strip()
                                print(f"[DEBUG] Regex parsed - type: {f_type}, name: {f_name}")
                                exec_status = _create_file_internal(f_type, f_name, f_info)
                                final_msg = f"{exec_status} (Auto-formatted)"
                            else:
                                final_msg = f"File creation failed: Could not parse command format"
                                print(f"[DEBUG] Failed to parse: {clean_reply}")
                        conversation_history.append({"role": "user", "content": text})
                        conversation_history.append({"role": "assistant", "content": final_msg})
                        return final_msg
                except Exception as e: 
                    print(f"Parser Error: {e}")
                    import traceback
                    traceback.print_exc()
            
            conversation_history.append({"role": "user", "content": text})
            conversation_history.append({"role": "assistant", "content": reply})
            return reply
        
            error_msg = data.get('error', {}).get('message', 'Unknown API Error')
        print(f"Groq API Error: {error_msg}")
        return f"त्रुटि: {error_msg}"

    except Exception as e:
        print(f"Connection/JSON Error: {e}")
        return "कनेक्शन त्रुटि। कृपया फिर से प्रयास करें।"

def _get_input_device_id():
    """Return a valid input device ID. If MIC_DEVICE_ID is set but is an output device, use default input."""
    if MIC_DEVICE_ID is None: return None
    try:
        sd.query_devices(MIC_DEVICE_ID, kind='input')
        return MIC_DEVICE_ID
    except ValueError: return None

def _list_input_devices():
    print("\n--- Available Input Devices ---")
    try:
        devices = sd.query_devices()
        input_devices = [d for d in devices if d['max_input_channels'] > 0]
        for i, d in enumerate(input_devices):
            print(f"Index {d['index']}: {d['name']}")
        print("-------------------------------")
    except: pass

# Global variable for manual threshold control
MANUAL_THRESHOLD = None  # Set this to override auto-calibration (e.g., 0.02)

# Recent audio buffer for noise analysis
recent_volumes = []
MAX_VOLUME_HISTORY = 50

def calibrate_mic(duration=1.0):
    """Improved calibration with better noise analysis"""
    print("[Voice] माइक्रोफोन कैलिब्रेट हो रहा है... (1 सेकंड शांत रहें)")
    device_id = _get_input_device_id()
    buffer = []
    
    def callback(indata, frames, time, status):
        buffer.append(np.abs(indata).mean())
    
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=callback, device=device_id):
        sd.sleep(int(duration * 1000))
        
    if not buffer: 
        return 0.015  # Default threshold if calibration fails
    
    # Better noise analysis
    avg_noise = np.mean(buffer)
    median_noise = np.median(buffer)
    max_noise = np.max(buffer)
    std_noise = np.std(buffer)
    
    print(f"[Voice] Noise Stats - Avg: {avg_noise:.6f}, Median: {median_noise:.6f}, Max: {max_noise:.6f}, Std: {std_noise:.6f}")
    
    # Use median instead of mean for more robust threshold
    # Add 3x standard deviation for safety margin
    threshold = max(0.015, median_noise + (std_noise * 3))
    
    # Cap the threshold to reasonable range
    threshold = min(threshold, 0.15)
    
    print(f"[Voice] Threshold Set: {threshold:.6f}")
    print(f"[Voice] Speak clearly - Volume should be > {threshold:.6f}")
    return threshold

def record_audio(max_duration=10, silence_duration=1.5, min_speech_duration=0.5):
    """Improved recording with better voice detection and visual feedback"""
    global recent_volumes, MANUAL_THRESHOLD
    
    device_id = _get_input_device_id()
    
    # Calibration with option for manual override
    if MANUAL_THRESHOLD is not None:
        threshold = MANUAL_THRESHOLD
        print(f"[Voice] Using manual threshold: {threshold:.5f}")
    else:
        threshold = calibrate_mic(1.0)
    
    print("👂 [Voice] Listening... (Speak clearly)")
    print("         बोलिए... (स्पष्ट बोलें)")
    
    # Clear queue
    while not audio_queue.empty(): 
        audio_queue.get()
    
    recorded_chunks = []
    silence_samples = 0
    speech_started = False
    speech_samples = 0
    max_silence_samples = int(silence_duration * SAMPLE_RATE)
    min_speech_samples = int(min_speech_duration * SAMPLE_RATE)
    max_samples = int(max_duration * SAMPLE_RATE)
    
    # Visual indicator of listening
    listen_start = time.time()
    last_indicator = time.time()
    
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', callback=audio_callback, device=device_id):
        total_samples = 0
        
        while total_samples < max_samples:
            try:
                # Visual indicator every 0.5 seconds
                if time.time() - last_indicator > 0.5:
                    elapsed = time.time() - listen_start
                    print(f"⏱️  Listening... {elapsed:.1f}s", end="\r")
                    last_indicator = time.time()

                chunk = audio_queue.get(timeout=0.05)
                volume = np.abs(chunk).mean()
                
                # Track recent volumes for adaptive threshold
                recent_volumes.append(volume)
                if len(recent_volumes) > MAX_VOLUME_HISTORY:
                    recent_volumes.pop(0)
                
                # Speech Detection with better logic
                if not speech_started:
                    # Need consistent volume above threshold (not just spike)
                    if len(recent_volumes) >= 3:
                        recent_avg = np.mean(recent_volumes[-3:])
                        if recent_avg > threshold * 1.2:  # Must exceed threshold by 20%
                            speech_started = True
                            print(f"\n🎤 [Voice] Speech detected! (Vol: {volume:.4f})")
                            print("         आवाज सुनी गई!")
                            # Keep pre-speech buffer
                            if len(recorded_chunks) > 10:
                                recorded_chunks = recorded_chunks[-10:]
                        else:
                            # Keep small buffer
                            if len(recorded_chunks) > 10:
                                recorded_chunks.pop(0)
                            recorded_chunks.append(chunk)
                            continue
                    else:
                        recorded_chunks.append(chunk)
                        continue
                
                # Recording speech
                recorded_chunks.append(chunk)
                total_samples += len(chunk)
                
                # Silence Detection - must be consistently below threshold
                if volume < threshold * 0.8:
                    silence_samples += len(chunk)
                    if silence_samples >= max_silence_samples:
                        if speech_samples >= min_speech_samples:
                            print("\n✓ [Voice] Speech complete")
                            break
                        else:
                            # Too short - false trigger
                            print(f"\n⚠ [Voice] Too short ({speech_samples/SAMPLE_RATE:.1f}s), resetting...")
                            speech_started = False
                            recorded_chunks = recorded_chunks[-5:]
                            speech_samples = 0
                            silence_samples = 0
                else:
                    silence_samples = 0
                    speech_samples += len(chunk)
                    
            except queue.Empty:
                if not speech_started:
                    # Timeout after 8 seconds of no speech
                    if time.time() - listen_start > 8:
                        print("\n⏰ [Voice] Timeout - no speech detected")
                        return None
                    continue
                break
    
    print()  # New line after progress indicator
    
    if not recorded_chunks or not speech_started:
        print("[Voice] No speech recorded")
        return None
    
    full_audio = np.concatenate(recorded_chunks)
    duration = len(full_audio) / SAMPLE_RATE
    max_amp = np.max(np.abs(full_audio))
    
    print(f"[Voice] Recorded: {duration:.2f}s, Max Volume: {max_amp:.4f}")
    
    # Quality checks
    if max_amp < 0.01:
        print("[Voice] Too quiet - please speak louder")
        return None
    
    if duration < 0.3:
        print("[Voice] Too short")
        return None
    
    if duration > 9:
        print("[Voice] Too long - please speak in shorter phrases")
        # Trim to 9 seconds
        full_audio = full_audio[:int(9 * SAMPLE_RATE)]
    
    return full_audio

def transcribe_with_groq(audio_data):
    """Transcribes in-memory using Groq API with enhanced Hindi recognition."""
    import io
    import wave
    
    # Enhanced audio preprocessing for Hindi
    max_vol = np.max(np.abs(audio_data))
    if max_vol > 0: 
        audio_data = audio_data / max_vol
    
    # Noise reduction for clearer Hindi speech
    audio_data = audio_data * 1.2  # Slight volume boost
    audio_data = np.clip(audio_data, -1.0, 1.0)  # Prevent clipping
    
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
        
        # Enhanced prompt for better Hindi recognition with context
        hindi_prompt = """IRIS, ek Hindi voice assistant jo Hindi, English, Hinglish sab samajhti hai. 
        Common commands: volume badhao/ghatao, brightness badhao, file banayo, message bhejo, 
        whatsapp kholo, google kholo, youtube kholo, band karo, restart karo.
        Recognize Indian names, numbers, and mixed Hindi-English speech accurately."""
        
        files = {
            'file': ('audio.wav', byte_io, 'audio/wav'), 
            'model': (None, 'whisper-large-v3-turbo'),
            'response_format': (None, 'json'),
            'language': (None, 'hi'),
            'temperature': (None, '0.0'),  # Lower temperature for more accurate recognition
            'prompt': (None, hindi_prompt)
        }
        
        print("[STT] Hindi recognition processing...")
        response = requests.post(url, headers=headers, files=files, timeout=8)  # Reduced timeout for speed
        
        if response.status_code == 200:
            result = response.json()
            text = result.get('text', '').strip()
            
            # Enhanced hallucination filtering for Hindi
            text_lower = text.lower().strip().strip('.').strip(',').strip('।')
            hallucinations = [
                "iris, a professional ai assistant in english",
                "a professional ai assistant in english",
                "iris ek hindi voice assistant",
                "iris hindi voice assistant",
                "you",
                "",
                "thank you",
                "dhanyavad",
                "धन्यवाद",
                "ok",
                "okay",
                "theek hai",
                "ठीक है"
            ]
            
            if text_lower in hallucinations or len(text_lower) < 2:
                print(f"[STT] Ignored: '{text}'")
                return None
            
            print(f"[STT] Recognized: '{text}'")
            return text
        else:
            print(f"[STT] API Error: {response.status_code}")
            return None
            
    except requests.Timeout:
        print("[STT] Timeout - recognition took too long")
        return None
    except Exception as e:
        print(f"[STT] Error: {e}")
        return None

# Common Hindi command patterns for faster recognition
HINDI_COMMAND_PATTERNS = {
    # Volume commands
    "volume": ["volume", "वॉल्यूम", "आवाज", "awaz"],
    "badhao": ["badhao", "बढ़ाओ", "बढ़ा", "tez", "तेज", "up", "बढ़ाओ"],
    "ghatao": ["ghatao", "घटाओ", "कम", "kam", "down", "धीमा", "slow"],
    "mute": ["mute", "म्यूट", "chup", "चुप", "silent", "quiet"],
    
    # Brightness commands
    "brightness": ["brightness", "ब्राइटनेस", "roshni", "रोशनी", "chamak", "चमक"],
    
    # File commands
    "file": ["file", "फाइल", "banayo", "बनाओ", "create", "बनाओ", "document", "doc"],
    "excel": ["excel", "excel sheet", "spreadsheet"],
    "ppt": ["ppt", "presentation", "slide", "slides"],
    
    # WhatsApp commands
    "whatsapp": ["whatsapp", "व्हाट्सएप", "message", "मैसेज", "msg", "भेजो", "bhejo"],
    
    # System commands
    "open": ["open", "खोलो", "kholo", "start", "chalu", "चालू"],
    "band": ["band", "बंद", "close", "exit", "quit", "stop"],
    "shutdown": ["shutdown", "बंद", "off", "band karo"],
    "restart": ["restart", "रीस्टार्ट", "firse", "फिर से"],
    
    # Search commands
    "search": ["search", "खोजो", "khojo", "google", "googal", "गूगल", "find", "dhundo", "ढूंढो"],
    
    # Vision commands
    "vision": ["dikhao", "दिखाओ", "dekho", "देखो", "kya hai", "क्या है", "see", "look"],
}

def enhance_hindi_recognition(text):
    """Enhance and correct common Hindi command recognition errors"""
    if not text:
        return text
    
    text_lower = text.lower()
    corrections = {
        "iris": "",
        "hey": "",
        "hello": "",
        # Common recognition fixes
        "bhajo": "bhejo",
        "bhejo": "bhejo",
        "bhej": "bhejo",
        "bhejo": "bhejo",
        "vadhao": "badhao",
        "badha": "badhao",
        "tej": "tez",
        "khol": "kholo",
        "khul": "kholo",
        "bandh": "band",
        "kam": "kam",
    }
    
    for wrong, correct in corrections.items():
        text_lower = text_lower.replace(wrong, correct)
    
    return text_lower

def listen(use_fallback=True):
    """Enhanced listen function optimized for Hindi speech."""
    try:
        # Fast audio recording optimized for Hindi
        print("\n" + "="*50)
        print("[Hindi] सुन रही हूं...")
        print("="*50)
        audio_data = record_audio()
        
        if audio_data is None: 
            print("[Hindi] कोई आवाज नहीं सुनी गई")
            speak("मुझे आपकी आवाज सुनाई नहीं दी। कृपया फिर से बोलें।")
            return None
        
        print("[Hindi] समझ रही हूं...")
        
        # Parallel transcription with timeout
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(transcribe_with_groq, audio_data)
            try:
                text = future.result(timeout=8)  # 8 second timeout
            except concurrent.futures.TimeoutError:
                print("[Hindi] समय समाप्त - Transcription timeout")
                speak("समय समाप्त हो गया। कृपया फिर से कोशिश करें।")
                return None
        
        if text:
            # Enhance recognition
            text = enhance_hindi_recognition(text)
            print(f"[Hindi] समझा: '{text}'")
            return text
        else:
            speak("मुझे समझ नहीं आया। कृपया फिर से बोलें।")
            return None
            
    except KeyboardInterrupt: 
        return None
    except Exception as e:
        print(f"[Hindi] STT Error: {e}")
        speak("कोई त्रुटि हुई। कृपया फिर से कोशिश करें।")
        return None


def test_microphone():
    """Test microphone and show volume levels in real-time"""
    print("\n" + "="*60)
    print("माइक्रोफोन टेस्ट - MICROPHONE TEST")
    print("="*60)
    print("\nSpeak into your microphone and watch the volume levels.")
    print("बोलिए और वॉल्यूम लेवल देखिए।\n")
    
    device_id = _get_input_device_id()
    test_buffer = []
    start_time = time.time()
    
    def test_callback(indata, frames, time_info, status):
        volume = np.abs(indata).mean()
        test_buffer.append(volume)
        
        # Visual volume meter
        bars = int(volume * 200)
        bar_str = "█" * bars + "░" * (30 - bars)
        print(f"\rVolume: [{bar_str}] {volume:.4f}", end="")
    
    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, 
                           dtype='float32', callback=test_callback, device=device_id):
            print("Recording for 5 seconds... (5 सेकंड के लिए रिकॉर्डिंग)")
            sd.sleep(5000)
    except Exception as e:
        print(f"\n[Error] Cannot access microphone: {e}")
        return False
    
    print("\n")
    print("="*60)
    print("टेस्ट परिणाम - TEST RESULTS")
    print("="*60)
    
    if test_buffer:
        avg_vol = np.mean(test_buffer)
        max_vol = np.max(test_buffer)
        min_vol = np.min(test_buffer)
        
        print(f"Average Volume: {avg_vol:.4f}")
        print(f"Max Volume: {max_vol:.4f}")
        print(f"Min Volume: {min_vol:.4f}")
        
        # Recommendations
        print("\nसुझाव - RECOMMENDATIONS:")
        if max_vol < 0.01:
            print("❌ VERY QUIET - माइक्रोफोन बहुत धीमा है")
            print("   → Speak louder (जोर से बोलें)")
            print("   → Check microphone position (माइक की जांच करें)")
            return False
        elif max_vol < 0.05:
            print("⚠️  LOW VOLUME - कम आवाज")
            print("   → Speak a bit louder (थोड़ा जोर से बोलें)")
            return True
        elif max_vol > 0.3:
            print("⚠️  VERY LOUD - बहुत तेज")
            print("   → Speak softer (धीरे बोलें)")
            print("   → Or adjust microphone gain (माइक गेन कम करें)")
            return True
        else:
            print("✅ GOOD VOLUME - अच्छी आवाज")
            print("   → Your microphone is working well (माइक्रोफोन ठीक काम कर रहा है)")
            return True
    
    print("="*60)
    return True

def safe_print(text):
    """Print text safely handling encoding errors"""
    try:
        print(text)
    except UnicodeEncodeError:
        # Remove non-ASCII characters and print
        safe_text = text.encode('ascii', 'ignore').decode('ascii')
        print(safe_text)

def run_loop():
    safe_print("\n" + "="*60)
    safe_print("🎙️  आईआरआईएस - हिंदी वॉयस असिस्टेंट")
    safe_print("   IRIS - Hindi Voice Assistant")
    safe_print("="*60)
    
    # Test microphone first
    safe_print("\n🔧 पहले माइक्रोफोन टेस्ट करते हैं...")
    safe_print("   Let's test your microphone first...\n")
    
    mic_ok = test_microphone()
    
    if not mic_ok:
        print("\n⚠️  माइक्रोफोन समस्या - MICROPHONE ISSUE")
        print("   1. Check if microphone is connected (माइक्रोफोन जांचें)")
        print("   2. Check microphone permissions (परमिशन जांचें)")
        print("   3. Try adjusting microphone volume (वॉल्यूम एडजस्ट करें)")
        print("\n   Press Enter to try anyway, or Ctrl+C to exit...")
        input()
    
    print("\n" + "="*60)
    print("🚀 शुरू कर रहे हैं - STARTING")
    print("="*60)
    
    # Initialize voice-triggered vision system
    print("\n[आईआरआईएस] विजन सिस्टम शुरू हो रहा है...")
    from voice_vision_system import initialize_voice_vision
    vision_initialized = initialize_voice_vision()
    if vision_initialized:
        print("[आईआरआईएस] विजन सिस्टम तैयार! आप यह कह सकते हैं:")
        print("       - 'तुम क्या देख रहे हो'")
        print("       - 'मेरे हाथ में क्या है'")
        print("       - 'बाएं/दाएं क्या है'")
    else:
        print("[आईआरआईएस] विजन सिस्टम शुरू करने में विफल")
    
    _list_input_devices()
    
    print("\n" + "="*60)
    print("✅ तैयार! बोलिए - READY! Speak now")
    print("   Tips:")
    print("   • Speak clearly (स्पष्ट बोलें)")
    print("   • Speak at normal volume (सामान्य आवाज में)")
    print("   • Wait for the beep before speaking (बीप के बाद बोलें)")
    print("="*60 + "\n")
    
    # Help message
    print("📚 कुछ उदाहरण कमांड - Sample Commands:")
    print("   • 'वॉल्यूम बढ़ाओ' (Volume up)")
    print("   • 'व्हाट्सएप खोलो' (Open WhatsApp)")
    print("   • 'मॉम को मैसेज भेजो' (Send message to mom)")
    print("   • 'गूगल खोलो' (Open Google)")
    print("   • Press Ctrl+C to exit (बंद करने के लिए Ctrl+C)\n")
    
    while True:
        try:
            user_text = listen()
            if not user_text: 
                # If no text, continue but add a small delay to avoid rapid looping
                time.sleep(0.5)
                continue
            
            # Handle WhatsApp state machine
            global whatsapp_state
            if whatsapp_state["waiting_for"] == "contact":
                # User provided contact name/number after being asked
                contact_input = user_text.strip()
                # Check if it's a saved contact
                if contact_input.lower() in CONTACTS:
                    whatsapp_state["contact_name"] = contact_input
                    whatsapp_state["contact_number"] = CONTACTS[contact_input.lower()]
                else:
                    # Treat as phone number
                    import re
                    phone_match = re.search(r'\d{10,}', contact_input.replace(" ", ""))
                    if phone_match:
                        whatsapp_state["contact_name"] = contact_input
                        whatsapp_state["contact_number"] = phone_match.group()
                    else:
                        speak("कृपया सही संपर्क नाम या फोन नंबर बताएं।")
                        continue
                
                # Open WhatsApp and search
                speak(f"{whatsapp_state['contact_name']} को मैसेज भेजने के लिए व्हाट्सएप खोल रही हूं...")
                open_whatsapp()
                time.sleep(3)
                search_contact(whatsapp_state["contact_name"])
                whatsapp_state["waiting_for"] = "message"
                speak(f"{whatsapp_state['contact_name']} को क्या मैसेज भेजना चाहते हैं?")
                continue
            
            elif whatsapp_state["waiting_for"] == "message":
                # User provided the message, now send it
                message = user_text
                speak(f"{whatsapp_state['contact_name']} को मैसेज भेज रही हूं...")
                type_and_send_message(message)
                speak(f"{whatsapp_state['contact_name']} को मैसेज सफलतापूर्वक भेज दिया गया!")
                # Reset state
                whatsapp_state["waiting_for"] = None
                whatsapp_state["contact_name"] = None
                whatsapp_state["contact_number"] = None
                continue
            
            ai_reply = ask_groq(user_text)
            speak(ai_reply)
            
        except KeyboardInterrupt: 
            print("\n\n👋 अलविदा! Goodbye!")
            speak("अलविदा! मैं यहाँ हूं जब भी आपको जरूरत हो।")
            break
        except Exception as e: 
            print(f"\n[Error] {e}")
            speak("कोई समस्या हुई। कृपया फिर से कोशिश करें।")

if __name__ == "__main__":
    run_loop()
