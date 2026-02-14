#!/usr/bin/env python3
"""
IRIS AI Assistant - Main Entry Point
=====================================
Hindi Voice Assistant with Real-time Search & Vision

Usage:
    python run.py              - Start IRIS normally
    python run.py --voice-only - Start without overlay UI
    python run.py --test       - Run tests
    python run.py --help       - Show this help
"""

import sys
import os

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

def main():
    """Main entry point for IRIS"""
    args = sys.argv[1:]
    
    if '--help' in args or '-h' in args:
        print(__doc__)
        return
    
    if '--test' in args:
        print("IRIS Test Suite")
        print("=" * 50)
        print("Available tests:")
        print("  python tests/test_search_brain.py    - Test search functionality")
        print("  python tests/test_detection.py       - Test vision detection")
        print("  python tests/test_ipc.py             - Test IPC communication")
        print("  python tests/test_mic.py             - Test microphone")
        print("  python tests/test_whatsapp.py        - Test WhatsApp automation")
        return
    
    if '--voice-only' in args:
        print("Starting IRIS in voice-only mode...")
        try:
            from iris import main as iris_main
            iris_main()
        except KeyboardInterrupt:
            print("\nIRIS stopped by user.")
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("Starting IRIS with overlay UI...")
        print("=" * 50)
        try:
            # Add both src/ and project root to path so all imports resolve
            project_root = os.path.dirname(os.path.abspath(__file__))
            src_dir = os.path.join(project_root, 'src')
            ui_dir = os.path.join(project_root, 'ui')
            
            for p in [project_root, src_dir, ui_dir]:
                if p not in sys.path:
                    sys.path.insert(0, p)
            
            # Launch the PyQt6 GUI
            from assistant_ui import IrisMainWindow
            from PyQt6.QtWidgets import QApplication
            
            app = QApplication(sys.argv)
            window = IrisMainWindow()
            window.show()
            sys.exit(app.exec())
        except KeyboardInterrupt:
            print("\nIRIS stopped by user.")
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    main()
