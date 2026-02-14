# IRIS Project Structure

## Overview
IRIS (Intelligent Responsive Interface System) is a Hindi Voice Assistant with real-time web search and computer vision capabilities.

## Directory Structure

```
IRIS/
├── .venv/                  # Python virtual environment
├── __pycache__/            # Python cache files
├── audio/                  # Audio output files (TTS cache)
│   ├── tts_output.mp3
│   ├── tts_output.wav
│   └── tts_chunk_*.mp3
├── brains/                 # AI brain modules
│   ├── __init__.py
│   └── search_brain.py     # DuckDuckGo + Groq search integration
├── docs/                   # Documentation
│   ├── requirements.txt    # Python dependencies
│   ├── SEARCH_BRAIN_README.md
│   ├── WAKE_WORD_IMPLEMENTATION.md
│   └── WAKE_WORD_SETUP.md
├── logs/                   # Log files
│   └── overlay_config.json
├── models/                 # AI/ML models
│   ├── coco.names
│   ├── yolov4-tiny.cfg
│   └── yolov4-tiny.weights
├── scripts/                # Automation scripts
│   ├── create_shortcut.ps1
│   ├── launch_overlay.bat
│   └── run_iris_vision.py
├── src/                    # Source code
│   ├── assistant.py        # Main assistant logic
│   ├── iris.py            # Main entry point
│   ├── voice_vision_system.py
│   ├── yolov8_vision.py
│   ├── object_detector.py
│   ├── simple_detector.py
│   ├── whatsapp_automation.py
│   ├── overlay_service.py
│   ├── overlay_ipc.py
│   ├── overlay_widgets.py
│   └── overlay_watchdog.py
├── tests/                  # Test scripts
│   ├── check_audio.py
│   ├── debug_vision.py
│   ├── test_detection.py
│   ├── test_focused_detection.py
│   ├── test_ipc.py
│   ├── test_mic.py
│   ├── test_search_brain.py
│   ├── test_web.py
│   └── test_whatsapp.py
├── ui/                     # User interface files
│   ├── assistant_ui.py
│   ├── index.html
│   ├── index_backup.html
│   └── logo.png
├── utils/                  # Utility scripts (empty - for future use)
├── temp/                   # Temporary files (empty - for future use)
├── run.py                  # Main launcher script
└── overlay.log            # Runtime logs (in use)
```

## Quick Start

### 1. Run IRIS with Overlay UI
```bash
python run.py
```

### 2. Run IRIS Voice-Only Mode
```bash
python run.py --voice-only
```

### 3. Run Tests
```bash
python run.py --test
```

Or run specific tests:
```bash
python tests/test_search_brain.py
python tests/test_detection.py
```

## Module Descriptions

### Core Modules (src/)

#### assistant.py
- **Purpose**: Main assistant logic with voice recognition, TTS, and command processing
- **Key Features**:
  - Groq API integration for speech-to-text and chat completion
  - Edge-TTS for Hindi voice synthesis
  - Real-time web search with DuckDuckGo
  - System control (volume, brightness, app launching)
  - File creation (Excel, PowerPoint, Word)

#### iris.py
- **Purpose**: Alternative entry point with PyQt6 overlay UI
- **Key Features**:
  - Wake word detection ("computer", "Hey Iris")
  - Floating overlay interface
  - Web-based UI with HTML/CSS
  - System tray integration

#### voice_vision_system.py
- **Purpose**: Voice-triggered computer vision system
- **Key Features**:
  - YOLOv8n object detection
  - Region-based detection (center, left, right)
  - AI-enhanced scene analysis with Gemini

#### yolov8_vision.py
- **Purpose**: YOLOv8n Nano object detector
- **Key Features**:
  - Fast, lightweight detection
  - 80+ COCO class support
  - CPU-optimized for 4GB RAM systems

#### object_detector.py
- **Purpose**: YOLOv4-tiny object detection with OCR
- **Key Features**:
  - Real-time object detection
  - Tesseract OCR integration
  - Optimized for accuracy

#### whatsapp_automation.py
- **Purpose**: WhatsApp Web automation
- **Key Features**:
  - Send messages to contacts
  - Contact management
  - Browser automation with pyautogui

#### Overlay System
- **overlay_service.py**: Floating overlay window with PyQt6
- **overlay_ipc.py**: Inter-process communication between assistant and overlay
- **overlay_widgets.py**: Custom UI widgets (buttons, status dots, mascot)
- **overlay_watchdog.py**: Process monitoring and restart functionality

### AI Brain Modules (brains/)

#### search_brain.py
- **Purpose**: Intelligent web search with AI summarization
- **Key Features**:
  - DuckDuckGo HTML/API search
  - Groq API summarization in Hindi
  - Query detection and extraction
  - Rate limiting and error handling

### Test Modules (tests/)

- **test_search_brain.py**: Tests DuckDuckGo + Groq search integration
- **test_detection.py**: Tests YOLO object detection
- **test_focused_detection.py**: Tests focused region detection
- **test_ipc.py**: Tests IPC communication
- **test_mic.py**: Tests microphone and audio input
- **test_whatsapp.py**: Tests WhatsApp automation
- **debug_vision.py**: Debug tool for vision system
- **check_audio.py**: Audio device checker

## Import Structure

All source files use the following pattern for imports:

```python
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import from src/
from src.module_name import ClassName

# Import from brains/
from brains import SomeClass
```

## Configuration

### API Keys (src/assistant.py)
```python
GROQ_API_KEY = "your-groq-api-key"
GROQ_MODEL = "llama-3.1-8b-instant"
GEMINI_API_KEY = "your-gemini-api-key"
```

### Voice Model Path (src/assistant.py)
```python
VOICE_MODEL_PATH = r"C:\voice_model\en_US-lessac-medium.onnx"
```

## Dependencies

See `docs/requirements.txt` for full list.

Key dependencies:
- PyQt6: GUI framework
- OpenCV: Computer vision
- Ultralytics: YOLOv8 models
- Groq: AI API
- Edge-TTS: Text-to-speech
- pycaw: Windows audio control

## Adding New Features

### Adding a New Source File
1. Create file in `src/` directory
2. Add import path at top:
   ```python
   import sys, os
   sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
   ```
3. Import from other modules using `from src.module import Class`

### Adding a New Test
1. Create file in `tests/` directory
2. Add import path at top (same as above)
3. Import from `src/` modules

### Adding a New Brain Module
1. Create file in `brains/` directory
2. Export in `brains/__init__.py`
3. Import from anywhere using `from brains import ModuleName`

## Troubleshooting

### Import Errors
Make sure the import path is added at the top of your file:
```python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```

### Module Not Found
Run from project root directory:
```bash
cd C:\Users\user\Desktop\IRIS
python run.py
```

### Audio Issues
Run `python tests/check_audio.py` to verify microphone

### Vision Issues
Run `python tests/debug_vision.py` to test camera and detection

## License

Private project - IRIS AI Assistant
