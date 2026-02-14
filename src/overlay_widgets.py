from PyQt6.QtWidgets import QWidget, QPushButton, QLabel, QHBoxLayout, QGraphicsDropShadowEffect, QMenu
from PyQt6.QtCore import Qt, QSize, QPropertyAnimation, pyqtProperty, QRectF, QTimer, pyqtSignal, QPoint, QPointF
from PyQt6.QtGui import QColor, QPainter, QBrush, QPen, QPainterPath, QLinearGradient, QRadialGradient, QAction, QPolygon, QFont

class StatusDot(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self.state = "idle"  # idle, listening, processing, speaking
        self.pulse = 0.0
        self.pulse_dir = 1
        
        # Animation timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(30)

    def set_state(self, state):
        self.state = state
        self.update()

    def update_animation(self):
        self.pulse += 0.05 * self.pulse_dir
        if self.pulse >= 1.0: self.pulse_dir = -1
        if self.pulse <= 0.0: self.pulse_dir = 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center = QPointF(20, 20)
        
        # Base colors
        color = QColor(42, 255, 95) # Iris Lime
        if self.state == "listening":
            color = QColor(42, 255, 95)
        elif self.state == "processing":
            color = QColor(255, 200, 0)
        elif self.state == "speaking":
            color = QColor(0, 200, 255)
            
        # Large outer glow
        glow_rad = 10 + (self.pulse * 5)
        grad = QRadialGradient(center, glow_rad)
        grad.setColorAt(0, QColor(color.red(), color.green(), color.blue(), int(150 + self.pulse * 50)))
        grad.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, glow_rad, glow_rad)
        
        # Inner core
        painter.setBrush(QBrush(color))
        painter.drawEllipse(center, 6, 6)
        
        # High-intensity center
        painter.setBrush(QBrush(QColor(255, 255, 255, 200)))
        painter.drawEllipse(center, 2, 2)

class ControlButton(QPushButton):
    def __init__(self, icon_name, parent=None):
        super().__init__(parent)
        self.setFixedSize(50, 42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.icon_name = icon_name
        self.is_active = False
        self.hover_opacity = 0
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_hover)
        self.timer.start(20)

    def set_active(self, active):
        # Force conversion to bool in case it's a string
        new_active = bool(active)
        print(f"[ControlButton] {self.icon_name} state change: {self.is_active} -> {new_active}", flush=True)
        self.is_active = new_active
        self.update()
        # Redundant update to ensure UI thread catches it
        QTimer.singleShot(10, self.update)

    def update_hover(self):
        if self.underMouse():
            if self.hover_opacity < 40: self.hover_opacity += 4
        else:
            if self.hover_opacity > 0: self.hover_opacity -= 4
        if self.hover_opacity > 0 or self.is_active:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Control Button Rect
        rect = self.rect().adjusted(2, 2, -2, -2)
        
        # Background Glassmorphism
        bg_alpha = 15 + self.hover_opacity
        if self.is_active: bg_alpha += 20
        
        painter.setBrush(QBrush(QColor(20, 20, 20, bg_alpha)))
        painter.setPen(QPen(QColor(255, 255, 255, 20 if not self.is_active else 60), 1))
        painter.drawRoundedRect(rect, 8, 8)
        
        # Icon Color
        icon_color = QColor(200, 200, 200)
        if self.is_active:
            icon_color = QColor(42, 255, 95) # Glowing Lime
            
        center = rect.center()
        pen = QPen(icon_color, 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        if self.icon_name == "mic":
            # Body
            painter.drawRoundedRect(center.x()-4, center.y()-9, 8, 12, 4, 4)
            # Stand
            path = QPainterPath()
            path.arcMoveTo(center.x()-7, center.y()-3, 14, 10, 180)
            path.arcTo(center.x()-7, center.y()-3, 14, 10, 180, 180)
            painter.drawPath(path)
            painter.drawLine(center.x(), center.y()+7, center.x(), center.y()+10)
        
        elif self.icon_name == "camera":
            painter.drawRoundedRect(center.x()-7, center.y()-5, 10, 10, 2, 2)
            poly = QPolygon([
                QPoint(center.x()+3, center.y()),
                QPoint(center.x()+8, center.y()-4),
                QPoint(center.x()+8, center.y()+4)
            ])
            painter.setBrush(QBrush(icon_color))
            painter.drawPolygon(poly)
            painter.setBrush(Qt.BrushStyle.NoBrush)

        elif self.icon_name == "screen":
            painter.drawRoundedRect(center.x()-9, center.y()-7, 18, 12, 2, 2)
            painter.drawLine(center.x()-5, center.y()+8, center.x()+5, center.y()+8)
            painter.drawPoint(center.x(), center.y()+2)
            
        # Red Slash if inactive
        if not self.is_active:
            slash_pen = QPen(QColor(255, 50, 50, 200), 2)
            slash_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(slash_pen)
            painter.drawLine(center.x()-8, center.y()+8, center.x()+8, center.y()-8)

class RobotMascot(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 50)
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.update)
        self.blink_timer.start(3000) # Blink every 3s
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center = self.rect().center()
        
        # Robot Head Outline (Modern, sleek)
        painter.setPen(QPen(QColor(60, 60, 60), 1))
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0, QColor(40, 40, 40))
        grad.setColorAt(1, QColor(15, 15, 15))
        painter.setBrush(grad)
        
        # Draw robot head shape
        path = QPainterPath()
        path.addRoundedRect(center.x()-18, center.y()-15, 36, 30, 12, 12)
        painter.drawPath(path)
        
        # Glowing Eyes
        import time
        t = time.time()
        # Blink every 30 units of t*10
        is_blinking = (int(t * 10) % 40 == 0)
        
        eye_color = QColor(42, 255, 95)
        painter.setBrush(QBrush(eye_color))
        painter.setPen(Qt.PenStyle.NoPen)
        
        if not is_blinking:
            # Glow
            eye_grad = QRadialGradient(center.x()-8, center.y()-2, 6)
            eye_grad.setColorAt(0, QColor(42, 255, 95, 100))
            eye_grad.setColorAt(1, Qt.GlobalColor.transparent)
            painter.setBrush(eye_grad)
            painter.drawEllipse(QPointF(center.x()-8, center.y()-2), 5, 5)
            painter.drawEllipse(QPointF(center.x()+8, center.y()-2), 5, 5)
            
            # Pupils
            painter.setBrush(QBrush(eye_color))
            painter.drawEllipse(QPointF(center.x()-8, center.y()-2), 2.5, 2.5)
            painter.drawEllipse(QPointF(center.x()+8, center.y()-2), 2.5, 2.5)
        else:
            # Blink slits
            painter.setPen(QPen(eye_color, 1.5))
            painter.drawLine(QPointF(center.x()-11, center.y()-2), QPointF(center.x()-5, center.y()-2))
            painter.drawLine(QPointF(center.x()+5, center.y()-2), QPointF(center.x()+11, center.y()-2))

class IrisEyeButton(QPushButton):
    long_press = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(50)
        self.pulse = 0
        self.pulse_dir = 1
        
        # Long press detection
        self.press_timer = QTimer(self)
        self.press_timer.setInterval(800) # 800ms for long press
        self.press_timer.setSingleShot(True)
        self.press_timer.timeout.connect(self._on_long_press)
        self.is_long_press = False

    def mousePressEvent(self, e):
        self.is_long_press = False
        self.press_timer.start()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self.press_timer.stop()
        if not self.is_long_press:
            super().mouseReleaseEvent(e)

    def _on_long_press(self):
        self.is_long_press = True
        self.long_press.emit()

    def update_animation(self):
        self.pulse += 5 * self.pulse_dir
        if self.pulse >= 100: self.pulse_dir = -1
        if self.pulse <= 0: self.pulse_dir = 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center = self.rect().center()
        cx = float(center.x())
        cy = float(center.y())
        
        # Eye glow
        glow_size = 30.0 + (self.pulse / 20.0)
        alpha = 100.0 + (self.pulse / 2.0)
        glow_radius = glow_size / 2.0
        
        gradient = QRadialGradient(cx, cy, glow_radius)
        gradient.setColorAt(0, QColor(42, 255, 95, int(alpha)))
        gradient.setColorAt(1, QColor(42, 255, 95, 0))
        
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), glow_radius, glow_radius)
        
        # Eye pupil
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.drawEllipse(center, 4, 4)
