import sys
import os
import threading
import time
import subprocess
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QScrollArea, QFrame, QTextEdit, QSizePolicy)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtCore import QUrl, QObject, pyqtSlot, pyqtSignal, Qt, QThread, QTimer
# Import QIcon for the window icon
from PyQt6.QtGui import QIcon
import assistant  # Backend logic

# --- Theme Configuration ---
COLOR_BG_DARK = "#050505"
COLOR_ACCENT_GREEN = "#2AFF5F"
COLOR_ACCENT_TEAL = "#00FFCC"
COLOR_TEXT_CHROME = "#E0E0E0"

# --- IPC Signals ---
class IPCSignals(QObject):
    command_received = pyqtSignal(str, dict)

# --- Bridge for HTML Communication ---
class Bridge(QObject):
    modeChanged = pyqtSignal(str)
    messageReceived = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.app_window = parent

    @pyqtSlot(str)
    def sendMessage(self, text):
        if self.app_window:
            # Schedule on main thread
            QTimer.singleShot(0, lambda: self.app_window.handle_user_input(text))

    @pyqtSlot(bool)
    def toggleMic(self, state=None):
        if self.app_window:
            QTimer.singleShot(0, lambda: self.app_window.toggle_listening(force_state=state))

class WorkerThread(QThread):
    result_ready = pyqtSignal(str, str) # type, content

    def __init__(self, task_type, content=None):
        super().__init__()
        self.task_type = task_type
        self.content = content

    def run(self):
        if self.task_type == "process":
            try:
                reply = assistant.ask_groq(self.content)
                self.result_ready.emit("reply", reply)
                # Speaking is blocking usually, in assistant.speak
                try:
                    assistant.speak(reply)
                except Exception as speak_error:
                    print(f"[WorkerThread] Speak error: {speak_error}")
                # Always emit done_speaking to reset the UI state
                self.result_ready.emit("done_speaking", "")
            except Exception as e:
                self.result_ready.emit("error", str(e))
        elif self.task_type == "listen":
            try:
                # Keep listening until we get valid speech or user stops
                max_retries = 3
                for attempt in range(max_retries):
                    print(f"[WorkerThread] Listening attempt {attempt + 1}/{max_retries}")
                    text = assistant.listen(use_fallback=False)
                    if text:
                        self.result_ready.emit("transcription", text)
                        return
                    # If no text, retry unless this was the last attempt
                    if attempt < max_retries - 1:
                        print(f"[WorkerThread] No speech detected, retrying...")
                        import time
                        time.sleep(0.5)  # Brief pause before retry
                # All retries exhausted
                self.result_ready.emit("listen_failed", "")
            except Exception as e:
                 self.result_ready.emit("error", str(e))

# Add OpenCV import at the top (can be inside if preferred, but top is standard)
import cv2
from PyQt6.QtGui import QImage, QPixmap
from simple_detector import detector

class CameraThread(QThread):
    frame_ready = pyqtSignal(QImage)
    objects_detected = pyqtSignal(list, str)  # detections, summary

    def __init__(self):
        super().__init__()
        self.running = False
        self.detection_enabled = False  # DISABLED by default for better performance
        self.frame_count = 0
        self.detection_interval = 60  # Run detection every 60 frames (~4 seconds at 15fps)

    def run(self):
        self.running = True
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            self.running = False
            return
        
        # Set lower resolution for better performance
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        cap.set(cv2.CAP_PROP_FPS, 15)  # Lower FPS for smoother UI

        # Load object detection model once at startup
        from object_detector import detector
        model_loaded = False
        if self.detection_enabled:
            try:
                if not detector.is_loaded:
                    detector.load_model()
                model_loaded = detector.is_loaded
            except Exception as e:
                print(f"Model load error: {e}")

        last_frame_time = time.time()
        frame_skip = 2  # Process every 2nd frame
        
        while self.running:
            ret, frame = cap.read()
            if not ret:
                break
            
            self.frame_count += 1
            
            # Skip frames for smoother UI
            if self.frame_count % frame_skip != 0:
                continue
            
            # Limit to 15 FPS max
            current_time = time.time()
            if current_time - last_frame_time < 0.066:  # 15 FPS = 66ms
                continue
            last_frame_time = current_time
            
            # Run detection only every 60 frames (~4 seconds at 15fps)
            if self.detection_enabled and model_loaded and self.frame_count % 60 == 0:
                try:
                    detections, summary = detector.detect_objects(frame)
                    if detections:
                        frame = detector.draw_detections(frame, detections)
                    self.objects_detected.emit(detections, summary)
                except Exception as e:
                    print(f"Detection error: {e}")
            
            # Resize frame for display to reduce processing
            display_frame = cv2.resize(frame, (320, 180))
            
            # Convert to RGB
            rgb_image = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()
            self.frame_ready.emit(qt_image)
            
            # Minimal sleep to prevent CPU spinning
            time.sleep(0.001)
        
        cap.release()

    def toggle_detection(self):
        """Toggle object detection on/off"""
        self.detection_enabled = not self.detection_enabled
        return self.detection_enabled

    def stop(self):
        self.running = False
        self.wait()



class IrisMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IRIS PRO")
        self.setGeometry(100, 100, 1200, 700) # Wider for 3-column layout
        
        # Set Application Icon
        try:
            icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception as e:
            print(f"Icon Error: {e}")

        self.setStyleSheet(f"background-color: {COLOR_BG_DARK}; color: {COLOR_TEXT_CHROME};")
        
        # Central Layout - Horizontal
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Left Sidebar (Visual Input / Camera)
        self.setup_left_sidebar(main_layout)

        # 2. Center Stage (Eye)
        self.setup_center_stage(main_layout)

        # 3. Right Sidebar (Chat Area)
        self.setup_right_sidebar(main_layout)

        # Bridge Setup
        self.bridge = Bridge(self)
        self.channel = QWebChannel()
        self.channel.registerObject("pyBridge", self.bridge)
        # Delay setting channel until page loads or immediately
        self.browser.page().setWebChannel(self.channel)
        
        # Set up chat display callback to capture all AI speech
        assistant.set_chat_display_callback(self._on_ai_speak)
        
        # Load HTML
        current_dir = os.path.dirname(os.path.abspath(__file__))
        html_path = os.path.join(current_dir, "index.html")
        if not os.path.exists(html_path):
             # Try backup/alternative
             backup_path = os.path.join(current_dir, "index_backup.html")
             if os.path.exists(backup_path):
                 html_path = backup_path
             else:
                 html_path = r"C:\Users\user\Desktop\IRIS\index.html"
        
        self.browser.setUrl(QUrl.fromLocalFile(html_path))
        
        # Set up JS callback after page loads - inject a callback function
        # that JavaScript can call to trigger Python actions
        self.browser.loadFinished.connect(self._on_page_loaded)
        
        self.listening = False
        self.worker = None
        self.camera_thread = None
    
    def _on_page_loaded(self, ok):
        """Called when the web page has finished loading"""
        print("\n" + "="*70)
        print("                    🤖 IRIS CONVERSATION LOG 🤖")
        print("="*70)
        print("All messages between you and IRIS will appear here")
        print("="*70 + "\n")
        print("[Main App] Page loaded, setting up bridge callback")
        # Inject a callback that JavaScript can call
        self.browser.page().runJavaScript("""
            window.pyCallback = function(action, data) {
                window.pendingAction = {action: action, data: data, timestamp: Date.now()};
                console.log('Pending action set:', action);
            };
            console.log('pyCallback registered');
        """)
        # Start polling for pending actions (will be triggered on demand)
        self._action_polling_active = True
        self._start_action_polling()
        
        # Signals for IPC
        self.ipc_signals = IPCSignals()
        self.ipc_signals.command_received.connect(self._process_overlay_command)
        
        # IPC Setup
        print("[Main App] Initializing IPC server...")
        assistant.init_ipc_server()
        if assistant.ipc_server:
            print("[Main App] IPC server initialized, setting callback")
            assistant.ipc_server.callback_handler = self.handle_overlay_command
            # Wait for server to actually start listening
            import time
            time.sleep(0.5)
        else:
            print("[Main App] WARNING: IPC server is None!")

        # Auto-launch the overlay bar as a background process
        print("[Main App] Launching overlay...")
        try:
            overlay_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay_service.py")
            if os.path.exists(overlay_script):
                print(f"[Main App] Starting overlay process: {overlay_script}")
                log_file = open(os.path.join(os.path.dirname(overlay_script), "overlay.log"), "w")
                self.overlay_process = subprocess.Popen(
                    [sys.executable, overlay_script],
                    cwd=os.path.dirname(overlay_script),
                    stdout=log_file,
                    stderr=log_file,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                print(f"[Main App] Overlay process PID: {self.overlay_process.pid}")
                # Wait a bit for overlay to start and connect
                import time
                time.sleep(1.0)
                print(f"[Main App] Overlay process status: {'running' if self.overlay_process.poll() is None else 'terminated'}")
            else:
                print(f"[Main App] Overlay script not found: {overlay_script}")
                self.overlay_process = None
        except Exception as e:
            print(f"[Main App] Failed to launch overlay: {e}")
            import traceback
            traceback.print_exc()
            self.overlay_process = None
        
        # Add welcome message to chat
        self.append_message("SYSTEM", "IRIS initialized. Click the mic button or type to start.")
    
    def _start_action_polling(self):
        """Poll for pending JavaScript actions"""
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._check_js_actions)
        # Poll every 2000ms (2 seconds) to reduce CPU usage significantly
        self._poll_timer.start(2000)
    
    def _check_js_actions(self):
        """Check if JavaScript has any pending actions"""
        # Only check if polling is active
        if not getattr(self, '_action_polling_active', False):
            return
        
        self.browser.page().runJavaScript("""
            (function() {
                if (window.pendingAction) {
                    var action = window.pendingAction;
                    window.pendingAction = null;
                    return JSON.stringify(action);
                }
                return null;
            })()
        """, self._handle_js_action)
    
    def _handle_js_action(self, result):
        """Handle action from JavaScript"""
        if result:
            try:
                import json
                action = json.loads(result)
                print(f"[Main App] JS Action: {action}")
                if action.get('action') == 'toggleMic':
                    # Handle state parameter if provided
                    state = action.get('state')
                    if state is not None:
                        self.toggle_listening(force_state=state)
                    else:
                        self.toggle_listening()
            except Exception as e:
                print(f"[Main App] Error handling JS action: {e}")
            
    def handle_overlay_command(self, message):
        cmd_type = message.get("type")
        print(f"[Main App] IPC Signal Emitting: {cmd_type}", flush=True)
        self.ipc_signals.command_received.emit(cmd_type, message)
        
    @pyqtSlot(str, dict)
    def _process_overlay_command(self, cmd_type, message):
        print(f"[Main App] Processing overlay command: {cmd_type}", flush=True)
        if cmd_type == "mic_toggle":
            print("[Main App] Toggling mic from overlay...")
            # Toggle mic - don't force, let it toggle naturally
            self.toggle_listening()
        elif cmd_type == "camera_toggle":
            print("[Main App] Toggling camera from overlay...")
            # Toggle camera - don't force, let it toggle naturally  
            self.toggle_camera()
        elif cmd_type == "open_iris":
            self.showNormal()
            self.activateWindow()
        elif cmd_type == "request_state":
            # Broadcast current state to sync overlay
            assistant.broadcast_mic_status(self.listening)
            assistant.broadcast_camera_status(self.camera_thread is not None)
            is_minimized = bool(self.windowState() & Qt.WindowState.WindowMinimized)
            assistant.broadcast_visibility(is_minimized)
            # Find current AI state
            state = "idle"
            if self.listening: state = "listening"
            # We don't track speaking/processing easily in UI var, but "idle" or "listening" is good start
            assistant.broadcast_state(state)

    def changeEvent(self, event):
        # Overlay stays visible regardless of main window state
        super().changeEvent(event)

    def setup_left_sidebar(self, layout):
        """Live Camera Feed on the top-left."""
        left_frame = QFrame()
        left_frame.setStyleSheet("background-color: #080808; border-right: 1px solid #111;")
        
        l_layout = QVBoxLayout(left_frame)
        l_layout.setContentsMargins(15, 15, 15, 15)
        l_layout.setSpacing(10)

        # Title
        title = QLabel("VISUAL INPUT")
        title.setFixedHeight(20)
        title.setStyleSheet(f"color: {COLOR_ACCENT_TEAL}; font-weight: bold; font-family: Consolas; letter-spacing: 2px; font-size: 12px;")
        l_layout.addWidget(title)

        # Camera Viewport - Fixed Height Rectangle (smaller for performance)
        self.camera_view = QLabel("Camera Off")
        self.camera_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_view.setStyleSheet("""
            QLabel {
                border: 2px dashed #222;
                border-radius: 10px;
                color: #444;
                font-family: Segoe UI;
                background-color: #050505;
            }
        """)
        self.camera_view.setScaledContents(True)
        self.camera_view.setFixedSize(240, 135)  # Smaller size for better performance
        l_layout.addWidget(self.camera_view)

        # Camera Control Buttons
        controls_layout = QHBoxLayout()
        
        self.cam_btn = QPushButton("START CAMERA")
        self.cam_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #111; 
                color: {COLOR_ACCENT_TEAL}; 
                border: 1px solid {COLOR_ACCENT_TEAL}; 
                border-radius: 5px; 
                font-weight: bold;
                padding: 8px;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: {COLOR_ACCENT_TEAL};
                color: #000;
            }}
            QPushButton:checked {{
                background-color: {COLOR_ACCENT_TEAL};
                color: #000;
            }}
        """)
        self.cam_btn.setCheckable(True)
        self.cam_btn.clicked.connect(self.toggle_camera)
        controls_layout.addWidget(self.cam_btn)
        
        self.detection_btn = QPushButton("DETECTION: OFF")
        self.detection_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #111; 
                color: #666; 
                border: 1px solid #666; 
                border-radius: 5px; 
                font-weight: bold;
                padding: 8px;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: #666;
                color: #000;
            }}
        """)
        self.detection_btn.clicked.connect(self.toggle_detection)
        controls_layout.addWidget(self.detection_btn)
        
        l_layout.addLayout(controls_layout)
        
        # Detection Info Display
        self.detection_info = QLabel("Detection: Waiting...")
        self.detection_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detection_info.setStyleSheet(f"""
            QLabel {{
                color: {COLOR_ACCENT_GREEN};
                font-family: Consolas;
                font-size: 10px;
                padding: 5px;
                background-color: #111;
                border-radius: 5px;
                border: 1px solid #222;
            }}
        """)
        self.detection_info.setWordWrap(True)
        self.detection_info.setMaximumHeight(60)
        l_layout.addWidget(self.detection_info)
        
        # Spacer
        l_layout.addStretch()

        layout.addWidget(left_frame, stretch=1)

    def toggle_camera(self, force_state=None):
        """Toggle camera state. If force_state is provided, set to that state."""
        # Determine actual current state from camera thread
        current_state = self.camera_thread is not None
        
        # Determine new state
        if force_state is not None:
            new_state = force_state
        else:
            new_state = not current_state
        
        print(f"[Main App] Toggle camera: current={current_state}, new={new_state}")
        
        # Only act if state actually changes
        if new_state == current_state:
            return
        
        # Update button state
        self.cam_btn.setChecked(new_state)
        
        if new_state:
            self.cam_btn.setText("STOP CAMERA")
            self.start_camera()
        else:
            self.cam_btn.setText("START CAMERA")
            self.stop_camera()
        
        # Broadcast the new status
        assistant.broadcast_camera_status(new_state)
        print(f"[Main App] Camera status broadcasted: {new_state}")

    def start_camera(self):
        print("[Main App] Starting camera...")
        if not self.camera_thread:
            # Ensure YOLOv8n detector is loaded before starting camera
            from object_detector import detector
            if not detector.is_loaded:
                print("Initializing YOLOv8n object detector...")
                detector.load_model()
            
            self.camera_thread = CameraThread()
            self.camera_thread.frame_ready.connect(self.update_camera_frame)
            self.camera_thread.objects_detected.connect(self.update_detection_info)
            self.camera_thread.start()
            self.camera_view.setStyleSheet("border: 1px solid #00FFCC; background-color: #000;")
            assistant.broadcast_camera_status(True)
            print("[Main App] Camera started, status broadcasted")

    def stop_camera(self):
        print("[Main App] Stopping camera...")
        if self.camera_thread:
            try:
                self.camera_thread.frame_ready.disconnect(self.update_camera_frame)
                self.camera_thread.objects_detected.disconnect(self.update_detection_info)
            except: pass
            self.camera_thread.stop()
            self.camera_thread = None
        
        self.camera_view.clear()
        self.camera_view.setText("Camera Off")
        self.camera_view.setStyleSheet("""
            QLabel {
                border: 2px dashed #222;
                border-radius: 10px;
                color: #444;
                font-family: Segoe UI;
                background-color: #050505;
            }
        """)
        self.detection_info.setText("Detection: Waiting...")
        assistant.broadcast_camera_status(False)
        print("[Main App] Camera stopped, status broadcasted")

    def toggle_detection(self):
        if self.camera_thread:
            enabled = self.camera_thread.toggle_detection()
            if enabled:
                self.detection_btn.setText("DETECTION: ON")
                self.detection_btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {COLOR_ACCENT_GREEN}; 
                        color: #000; 
                        border: 1px solid {COLOR_ACCENT_GREEN}; 
                        border-radius: 5px; 
                        font-weight: bold;
                        padding: 8px;
                        font-size: 11px;
                    }}
                    QPushButton:hover {{
                        background-color: #111;
                        color: {COLOR_ACCENT_GREEN};
                    }}
                """)
            else:
                self.detection_btn.setText("DETECTION: OFF")
                self.detection_btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: #111; 
                        color: #666; 
                        border: 1px solid #666; 
                        border-radius: 5px; 
                        font-weight: bold;
                        padding: 8px;
                        font-size: 11px;
                    }}
                    QPushButton:hover {{
                        background-color: #666;
                        color: #000;
                    }}
                """)
                self.detection_info.setText("Detection: Disabled")

    def update_detection_info(self, detections, summary):
        """Update the detection information display"""
        self.detection_info.setText(f"Detection: {summary}")
        
        # Also add to chat log for AI to see
        if detections:
            object_list = [d['class_name'] for d in detections]
            self.append_message("VISION", f"Detected: {', '.join(object_list)}")

    def update_camera_frame(self, frame):
        # Throttle UI updates to prevent jitter
        current_time = time.time()
        if not hasattr(self, '_last_frame_update'):
            self._last_frame_update = 0
        
        # Limit to 10 FPS for UI updates
        if current_time - self._last_frame_update < 0.1:
            return
        
        self._last_frame_update = current_time
        self.camera_view.setPixmap(QPixmap.fromImage(frame))

    def closeEvent(self, event):
        self.stop_camera()
        # Terminate overlay process when main app closes
        if hasattr(self, 'overlay_process') and self.overlay_process:
            try:
                self.overlay_process.terminate()
            except Exception:
                pass
        event.accept()

    def setup_center_stage(self, layout):
        """The Eye occupies the center."""
        self.screen_wrapper = QWidget()
        stack_layout = QVBoxLayout(self.screen_wrapper)
        stack_layout.setContentsMargins(0,0,0,0)
        
        # The Eye (WebEngine)
        self.browser = QWebEngineView()
        self.browser.setStyleSheet("background: transparent;")
        try:
            self.browser.page().setBackgroundColor(Qt.GlobalColor.transparent)
        except: pass 
        
        stack_layout.addWidget(self.browser)
        
        # Stretch factor 2 gives it more width than sidebars
        layout.addWidget(self.screen_wrapper, stretch=2)

    def setup_right_sidebar(self, layout):
        """Chat history and controls on the right."""
        right_frame = QFrame()
        right_frame.setStyleSheet("background-color: #080808; border-left: 1px solid #111;")
        
        r_layout = QVBoxLayout(right_frame)
        r_layout.setContentsMargins(15, 15, 15, 15)
        r_layout.setSpacing(10)
        
        # Title for Chat
        title = QLabel("LOGS // CHAT")
        title.setStyleSheet(f"color: {COLOR_ACCENT_TEAL}; font-weight: bold; font-family: Consolas; letter-spacing: 2px; font-size: 12px;")
        r_layout.addWidget(title)

        # Chat History Area
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)
        self.chat_history.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                color: #ccc;
                border: none;
                font-family: 'Segoe UI', sans-serif;
                font-size: 13px;
                line-height: 1.4;
            }}
        """)
        r_layout.addWidget(self.chat_history)

        # Input Controls Container
        controls = QFrame()
        controls.setStyleSheet("background-color: #000; border-radius: 10px; border: 1px solid #222;")
        c_layout = QHBoxLayout(controls)
        c_layout.setContentsMargins(5, 5, 5, 5)
        
        # Entry
        self.entry = QLineEdit()
        self.entry.setFixedHeight(30)
        self.entry.setPlaceholderText("Command...")
        self.entry.setStyleSheet(f"""
            QLineEdit {{
                background-color: transparent; 
                color: #fff; 
                border: none; 
                font-family: Segoe UI; 
                font-size: 13px;
            }}
        """)
        self.entry.returnPressed.connect(self.send_message)
        c_layout.addWidget(self.entry)
        
        # Send Button 
        self.send_btn = QPushButton("->")
        self.send_btn.setFixedSize(35, 35)
        self.send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #111; 
                color: {COLOR_ACCENT_TEAL}; 
                border: 1px solid {COLOR_ACCENT_TEAL}; 
                border-radius: 17px; 
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLOR_ACCENT_TEAL};
                color: #000;
            }}
        """)
        self.send_btn.clicked.connect(self.send_message)
        c_layout.addWidget(self.send_btn)
        
        r_layout.addWidget(controls)
        
        layout.addWidget(right_frame, stretch=1)

    def append_message(self, sender, text):
        timestamp = time.strftime("%H:%M")
        
        # Print to terminal for full conversation log
        if sender == "YOU":
            print("\n" + "="*60)
            print(f"🗣️  YOU [{timestamp}]: {text}")
            print("="*60)
        else:
            print(f"🤖 IRIS [{timestamp}]: {text}")
            print("-"*60)
        
        # Escape HTML special characters to prevent formatting issues
        import html
        text_escaped = html.escape(text)
        
        if sender == "YOU":
            # Right aligned bubble - using table for alignment in Qt Rich Text
            html = f"""
            <table width="100%" border="0" cellpadding="5">
                <tr>
                    <td align="right">
                        <span style="font-weight: bold; color: {COLOR_ACCENT_GREEN}; font-size: 10px;">{sender}</span>
                        <span style="color: #555; font-size: 9px;">{timestamp}</span>
                        <br>
                        <span style="color: #fff; font-size: 13px;">{text_escaped}</span>
                    </td>
                </tr>
            </table>
            """
        else:
            # Left aligned bubble
            html = f"""
            <table width="100%" border="0" cellpadding="5">
                <tr>
                    <td align="left">
                        <span style="font-weight: bold; color: {COLOR_ACCENT_TEAL}; font-size: 10px;">IRIS</span>
                        <span style="color: #555; font-size: 9px;">{timestamp}</span>
                        <br>
                        <span style="color: #ccc; font-size: 13px;">{text_escaped}</span>
                    </td>
                </tr>
            </table>
            """
        
        self.chat_history.append(html)
        # Add horizontal separator between messages
        self.chat_history.append("<hr style='border: none; border-top: 1px solid #222; margin: 2px 0;'>")
        # Scroll to bottom
        sb = self.chat_history.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_ai_speak(self, text):
        """Callback for when AI speaks - adds to chat history"""
        # Only add if not already added (to avoid duplicates)
        # This is called from assistant.speak(), so we add it as IRIS message
        if text and len(text.strip()) > 0:
            # Use QTimer to ensure it runs on main thread
            QTimer.singleShot(0, lambda: self.append_message("IRIS", text))

    def handle_user_input(self, text):
        self.set_eye_mode("thinking")
        self.append_message("YOU", text)
        
        # Start processing in background
        print(f"\n⚙️  Processing: '{text}'")
        print("   Waiting for IRIS response...")
        self.worker = WorkerThread("process", text)
        self.worker.result_ready.connect(self.handle_worker_result)
        self.worker.start()

    def send_message(self):
        text = self.entry.text().strip()
        if not text: return
        self.entry.clear()
        self.handle_user_input(text)

    def toggle_listening(self, force_state=None):
        """Toggle listening state. If force_state is provided, set to that state."""
        print(f"[Main App] Toggle listening: current={self.listening}, force={force_state}")
        
        # Determine new state
        if force_state is not None:
            new_state = force_state
        else:
            new_state = not self.listening
        
        # Only act if state actually changes
        if new_state == self.listening:
            return
        
        self.listening = new_state
        
        if self.listening:
            print("\n🎙️  MICROPHONE ACTIVATED - Speak now...")
            print("-"*60)
            self.set_eye_mode("listening")
            # Update mic button UI - use both functions for compatibility
            self.browser.page().runJavaScript("""
                if(window.updateMicUI) updateMicUI(true);
                if(window.updateMicButtonState) updateMicButtonState('listening');
            """)
            assistant.broadcast_mic_status(True)
            assistant.broadcast_state("listening")
            self.worker = WorkerThread("listen")
            self.worker.result_ready.connect(self.handle_worker_result)
            self.worker.start()
        else:
            print("\n🔇 MICROPHONE DEACTIVATED")
            print("-"*60)
            self.set_eye_mode("idle")
            # Update mic button UI - use both functions for compatibility
            self.browser.page().runJavaScript("""
                if(window.updateMicUI) updateMicUI(false);
                if(window.updateMicButtonState) updateMicButtonState('idle');
            """)
            assistant.broadcast_mic_status(False)
            assistant.broadcast_state("idle")

    def handle_worker_result(self, type, content):
        if type == "reply":
            # Check for eye brightness signal
            if content.startswith("EYE_BRIGHTNESS_SIGNAL:"):
                signal = content.replace("EYE_BRIGHTNESS_SIGNAL:", "")
                action, value = signal.split("|") if "|" in signal else (signal, "")
                
                if action == "set":
                    js_code = f"setEyeBrightness({value})"
                    self.browser.page().runJavaScript(js_code, lambda result: self.append_message("IRIS", result or f"Eye brightness set to {int(float(value)*100)}%"))
                elif action == "adjust":
                    js_code = f"adjustEyeBrightness({value})"
                    self.browser.page().runJavaScript(js_code, lambda result: self.append_message("IRIS", result or f"Eye brightness adjusted"))
                else:
                    self.browser.page().runJavaScript("setEyeBrightness(1.0)")
                    self.append_message("IRIS", "Eye brightness reset to 100%")
                self.set_eye_mode("idle")
            else:
                # Message is already added to chat by speak() callback
                # Just update the eye mode to speaking
                self.set_eye_mode("speaking")
        elif type == "transcription":
            print(f"\n🎤 Transcription received: '{content}'")
            self.listening = False
            self.browser.page().runJavaScript("if(window.updateMicUI) updateMicUI(false);")
            self.browser.page().runJavaScript("if(window.updateMicButtonState) updateMicButtonState('idle');")
            assistant.broadcast_mic_status(False)
            self.handle_user_input(content)
        elif type == "listen_failed":
            # Listen failed - turn off mic and reset UI
            print("[Main App] Listen failed, turning off mic")
            self.listening = False
            self.browser.page().runJavaScript("if(window.updateMicUI) updateMicUI(false);")
            self.browser.page().runJavaScript("if(window.updateMicButtonState) updateMicButtonState('idle');")
            self.set_eye_mode("idle")
            assistant.broadcast_mic_status(False)
            assistant.broadcast_state("idle")
        elif type == "done_speaking":
            self.set_eye_mode("idle")
            assistant.broadcast_state("idle")
            print("✅ AI finished speaking\n")
        elif type == "error":
            print(f"\n❌ ERROR: {content}\n")
            self.append_message("SYSTEM", f"Error: {content}")
            self.browser.page().runJavaScript("updateMicUI(false);")
            self.set_eye_mode("idle")

    def set_eye_mode(self, mode):
        if hasattr(self, 'browser'):
            self.browser.page().runJavaScript(f"if(window.setEyeMode) setEyeMode('{mode}');")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = IrisMainWindow()
    window.show()
    sys.exit(app.exec())
