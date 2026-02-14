"""Test IPC communication between main app and overlay"""
import sys
import os
import time

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.overlay_ipc import OverlayIPCServer, OverlayIPCClient

def test_ipc():
    print("=" * 50)
    print("Testing IPC Communication")
    print("=" * 50)
    
    received_messages = []
    
    def server_callback(message):
        print(f"[Server] Received: {message}")
        received_messages.append(message)
    
    def client_callback(message):
        print(f"[Client] Received: {message}")
        received_messages.append(message)
    
    def on_client_connected():
        print("[Client] Connected to server!")
    
    # Start server
    print("\n1. Starting IPC Server...")
    server = OverlayIPCServer(callback_handler=server_callback)
    time.sleep(1.0)  # Give server time to start listening
    
    # Start client
    print("\n2. Starting IPC Client...")
    client = OverlayIPCClient(
        callback_handler=client_callback,
        on_connected=on_client_connected
    )
    
    # Wait for connection
    print("\n3. Waiting for connection...")
    timeout = 10
    elapsed = 0
    while not client.connected and elapsed < timeout:
        time.sleep(0.5)
        elapsed += 0.5
        print(f"   Waiting... ({elapsed}s)")
    
    if not client.connected:
        print("[ERROR] Client failed to connect!")
        return False
    
    print("\n4. Testing message from client to server...")
    client.send({"type": "test", "direction": "client_to_server"})
    time.sleep(0.5)
    
    print("\n5. Testing message from server to client...")
    server.broadcast({"type": "test", "direction": "server_to_client"})
    time.sleep(0.5)
    
    print("\n6. Results:")
    print(f"   Received {len(received_messages)} messages")
    for i, msg in enumerate(received_messages):
        print(f"   Message {i+1}: {msg}")
    
    if len(received_messages) >= 2:
        print("\n✓ IPC Test PASSED!")
        return True
    else:
        print("\n✗ IPC Test FAILED!")
        return False

if __name__ == "__main__":
    success = test_ipc()
    sys.exit(0 if success else 1)
