import sys
import json
import os
import math
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QFrame, QGraphicsDropShadowEffect, QLabel, QVBoxLayout
from PyQt6.QtCore import Qt, QPoint, QRect, QPropertyAnimation, QEasingCurve, QTimer, pyqtSlot, QObject, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QBrush, QPen, QCursor

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

current_dir = os.path.dirname(os.path.abspath(__file__))

from src.overlay_widgets import StatusDot, ControlButton, RobotMascot
from src.overlay_ipc import OverlayIPCClient

class OverlaySignals(QObject):
    message_received = pyqtSignal(dict)

class FloatingOverlay(QMainWindow):
    def __init__(self):
        super().__init__()
        self.signals = OverlaySignals()
        self.signals.message_received.connect(self._handle_message_threaded)
        
        self.config_file = os.path.join(current_dir, "overlay_config.json")
        self.init_ui()
        self.load_config()
        self.init_ipc()
        self.idle_timer = QTimer(self)
        self.idle_timer.timeout.connect(self.enter_idle_mode)
        self.idle_timer.start(5000) # 5 seconds
        self.is_dragging = False
        self.drag_start_position = QPoint()

    def load_config(self):
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    x = config.get("x", 100)
                    y = config.get("y", 50)
                    self.move(x, y)
        except Exception as e:
            print(f"Error loading config: {e}")

    def save_config(self):
        try:
            config = {"x": self.x(), "y": self.y()}
            with open(self.config_file, 'w') as f:
                json.dump(config, f)
        except Exception as e:
            print(f"Error saving config: {e}")

    def init_ui(self):
        # Window Flags
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Dimensions
        self.setFixedSize(460, 64)
        
        # Central Widget (The Bar)
        self.central_widget = QWidget()
        self.central_widget.setObjectName("Container")
        # Premium Metallic / Glass look with top glow
        self.central_widget.setStyleSheet("""
            #Container {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a1a1a, stop:0.3 #0a0a0a, stop:1 #000000);
                border: 1px solid rgba(42, 255, 95, 30);
                border-top: 2px solid rgba(42, 255, 95, 80);
                border-radius: 30px;
            }
        """)
        self.setCentralWidget(self.central_widget)
        
        # Main Layout
        self.layout = QHBoxLayout(self.central_widget)
        self.layout.setContentsMargins(15, 0, 15, 0)
        self.layout.setSpacing(10)
        
        # --- LEFT SECTION: STATUS ---
        self.status_container = QWidget()
        self.status_layout = QHBoxLayout(self.status_container)
        self.status_layout.setContentsMargins(0, 0, 0, 0)
        self.status_layout.setSpacing(5)
        
        self.ai_indicator = StatusDot()
        self.status_layout.addWidget(self.ai_indicator)
        
        self.status_label = QLabel("Listening...")
        self.status_label.setStyleSheet("color: #2AFF5F; font-family: 'Segoe UI'; font-size: 14px; font-weight: 600;")
        self.status_label.setVisible(False)
        self.status_layout.addWidget(self.status_label)
        
        self.layout.addWidget(self.status_container)
        
        # Spacer
        self.layout.addStretch()
        
        # --- CENTER SECTION: CONTROLS ---
        self.controls_container = QWidget()
        self.controls_layout = QHBoxLayout(self.controls_container)
        self.controls_layout.setContentsMargins(0, 0, 0, 0)
        self.controls_layout.setSpacing(12)

        self.btn_mic = ControlButton("mic")
        self.btn_mic.clicked.connect(lambda: self.send_command("mic_toggle"))
        self.controls_layout.addWidget(self.btn_mic)
        
        self.btn_camera = ControlButton("camera")
        self.btn_camera.clicked.connect(lambda: self.send_command("camera_toggle"))
        self.controls_layout.addWidget(self.btn_camera)

        self.btn_screen = ControlButton("screen")
        # Screen sharing placeholder
        self.controls_layout.addWidget(self.btn_screen)
        
        self.layout.addWidget(self.controls_container)

        # Spacer
        self.layout.addStretch()
        
        # --- RIGHT SECTION: MASCOT ---
        self.right_container = QWidget()
        self.right_layout = QHBoxLayout(self.right_container)
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.right_layout.setSpacing(2)
        
        self.mascot = RobotMascot()
        self.mascot.setCursor(Qt.CursorShape.PointingHandCursor)
        # Clicking mascot opens main app
        self.mascot.mousePressEvent = self.on_mascot_click
        self.right_layout.addWidget(self.mascot)
        
        # Decoration dots
        self.dots_label = QLabel("...")
        self.dots_label.setStyleSheet("color: #2AFF5F; font-size: 18px; font-weight: bold; letter-spacing: 1px; margin-bottom: 4px;")
        self.right_layout.addWidget(self.dots_label)
        
        self.layout.addWidget(self.right_container)

        # Shadow Effect
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(0, 0, 0, 200))
        shadow.setOffset(0, 2)
        self.central_widget.setGraphicsEffect(shadow)

    def on_mascot_click(self, event):
        self.send_command("open_iris")

    def init_ipc(self):
        self.ipc_client = OverlayIPCClient(self.handle_ipc_message, self.on_ipc_connected)

    def on_ipc_connected(self):
        print("[Overlay] IPC connected, requesting current state...")
        self.send_command("request_state")

    def handle_ipc_message(self, message):
        # Called from background IPC thread
        self.signals.message_received.emit(message)

    @pyqtSlot(dict)
    def _handle_message_threaded(self, message):
        msg_type = message.get("type")
        print(f"[Overlay] Processing Message: {message}", flush=True)
        self._process_message(msg_type, message)

    def _process_message(self, msg_type, message):
        if msg_type == "state_update":
            state = message.get("state", "idle")
            self.ai_indicator.set_state(state)
            self.status_label.setVisible(state == "listening")
            if state == "listening":
                self.status_label.setText("Listening...")
            elif state == "processing":
                self.status_label.setText("Thinking...")
                self.status_label.setVisible(True)
            elif state == "speaking":
                self.status_label.setText("Speaking...")
                self.status_label.setVisible(True)
            else:
                self.status_label.setVisible(False)
            self.wake_up()
            
        elif msg_type == "mic_status":
            enabled = message.get("enabled", False)
            self.btn_mic.set_active(enabled)
            self.status_label.setVisible(enabled)
            self.wake_up()
            
        elif msg_type == "camera_status":
            enabled = message.get("enabled", False)
            self.btn_camera.set_active(enabled)
            self.wake_up()

    def send_command(self, cmd_type):
        self.wake_up()
        data = {"type": cmd_type}
        self.ipc_client.send(data)

    def close_overlay(self):
        self.save_config()
        QApplication.quit()

    def wake_up(self):
        self.setWindowOpacity(1.0)
        self.idle_timer.start(5000)

    def enter_idle_mode(self):
        if not self.underMouse():
            anim = QPropertyAnimation(self, b"windowOpacity")
            anim.setDuration(1000)
            anim.setStartValue(1.0)
            anim.setEndValue(0.7)
            anim.start()
            self._anim = anim

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_dragging = True
            self.drag_start_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.wake_up()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.is_dragging:
            self.move(event.globalPosition().toPoint() - self.drag_start_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.is_dragging:
            self.is_dragging = False
            self.snap_to_edge()
            event.accept()
            
    def enterEvent(self, event):
        self.wake_up()
        super().enterEvent(event)

    def snap_to_edge(self):
        screen = QApplication.primaryScreen().geometry()
        pos = self.pos()
        x, y = pos.x(), pos.y()
        w, h = self.width(), self.height()
        
        target_x = x
        target_y = y
        
        if x + w/2 < screen.width() * 0.33:
            target_x = 20
        elif x + w/2 > screen.width() * 0.66:
            target_x = screen.width() - w - 20
        else:
            target_x = (screen.width() - w) // 2

        if y + h/2 < screen.height() / 2:
            target_y = 20
        else:
            target_y = screen.height() - h - 60

        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(300)
        anim.setStartValue(pos)
        anim.setEndValue(QPoint(target_x, target_y))
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self.save_config)
        anim.start()
        self._snap_anim = anim

if __name__ == "__main__":
    app = QApplication(sys.argv)
    overlay = FloatingOverlay()
    overlay.show()
    sys.exit(app.exec())
