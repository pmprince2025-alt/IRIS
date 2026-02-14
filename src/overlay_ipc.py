import socket
import json
import threading
import time
import os

IPC_PORT = 19350
IPC_HOST = '127.0.0.1'

class OverlayIPCServer:
    def __init__(self, callback_handler=None):
        self.server_socket = None
        self.running = False
        self.clients = []
        self.callback_handler = callback_handler
        self.start_server()

    def start_server(self):
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((IPC_HOST, IPC_PORT))
            self.server_socket.listen(5)
            self.running = True
            
            threading.Thread(target=self._accept_clients, daemon=True).start()
            print(f"[IPC] Server started on port {IPC_PORT}")
        except Exception as e:
            print(f"[IPC] Server start failed: {e}")
            print("[IPC] Another instance may already be running on port", IPC_PORT)

    def _accept_clients(self):
        print("[IPC Server] Accept thread started, waiting for connections...")
        while self.running:
            try:
                print("[IPC Server] Waiting for client connection...")
                client_sock, addr = self.server_socket.accept()
                print(f"[IPC Server] Client connected from {addr}, total clients: {len(self.clients) + 1}")
                self.clients.append(client_sock)
                handler_thread = threading.Thread(target=self._handle_client, args=(client_sock,), daemon=True)
                handler_thread.start()
                print(f"[IPC Server] Client handler thread started")
            except Exception as e:
                print(f"[IPC Server] Accept error: {e}")
                break

    def _handle_client(self, client_sock):
        print(f"[IPC Server] Handler started for client")
        buffer = ""
        while self.running:
            try:
                data = client_sock.recv(4096).decode('utf-8')
                print(f"[IPC Server] Received data from client: {data[:50]}...")
                if not data:
                    print("[IPC Server] Client disconnected (no data)")
                    break
                
                buffer += data
                while '\n' in buffer:
                    message_str, buffer = buffer.split('\n', 1)
                    if not message_str.strip(): continue
                    
                    try:
                        message = json.loads(message_str)
                        print(f"[IPC Server] Parsed message: {message}")
                        if self.callback_handler:
                            print(f"[IPC Server] Calling callback")
                            self.callback_handler(message)
                        else:
                            print(f"[IPC Server] No callback handler set!")
                    except json.JSONDecodeError as e:
                        print(f"[IPC Server] Invalid JSON: {message_str}, error: {e}")
            except Exception as e:
                print(f"[IPC Server] Handler error: {e}")
                break
        
        print(f"[IPC Server] Removing client, remaining: {len(self.clients) - 1}")
        if client_sock in self.clients:
            self.clients.remove(client_sock)
        try:
            client_sock.close()
        except:
            pass

    def broadcast(self, message):
        """Send message to all connected overlay clients"""
        if not self.running: 
            print("[IPC Server] Cannot broadcast - server not running")
            return
        
        if not self.clients:
            print("[IPC Server] Cannot broadcast - no connected clients")
            return
        
        json_msg = json.dumps(message) + '\n'
        callbacks_to_remove = []
        
        print(f"[IPC Server] Broadcasting to {len(self.clients)} clients: {message}")
        
        for client in self.clients:
            try:
                client.sendall(json_msg.encode('utf-8'))
                print(f"[IPC Server] Broadcast sent to client")
            except Exception as e:
                print(f"[IPC Server] Broadcast failed: {e}")
                callbacks_to_remove.append(client)
        
        for client in callbacks_to_remove:
            if client in self.clients:
                self.clients.remove(client)
    
    def stop(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except: pass


class OverlayIPCClient:
    def __init__(self, callback_handler=None, on_connected=None):
        self.client_socket = None
        self.connected = False
        self.running = False
        self.callback_handler = callback_handler
        self.on_connected = on_connected
        self.connect()

    def connect(self):
        # Start connection attempt immediately - server should be ready
        print("[IPC Client] Starting connection loop...")
        threading.Thread(target=self._connect_loop, daemon=True).start()

    def _connect_loop(self):
        self.running = True
        while self.running:
            if not self.connected:
                try:
                    print(f"[IPC] Attempting to connect to {IPC_HOST}:{IPC_PORT}...")
                    self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    self.client_socket.connect((IPC_HOST, IPC_PORT))
                    self.connected = True
                    print("[IPC] Connected to Iris Main App")
                    if self.on_connected:
                        self.on_connected()
                    
                    # Start listening
                    threading.Thread(target=self._listen_loop, daemon=True).start()
                except Exception as e:
                    # Retry every 2 seconds if connection fails
                    print(f"[IPC] Connection failed: {e}, retrying...")
                    time.sleep(2)
            else:
                time.sleep(1)

    def _listen_loop(self):
        buffer = ""
        print("[IPC Client] Starting listen loop...")
        while self.connected and self.running:
            try:
                data = self.client_socket.recv(4096).decode('utf-8')
                if not data:
                    print("[IPC Client] No data received, connection closed")
                    self.connected = False
                    break
                
                buffer += data
                print(f"[IPC Client] Received data: {data[:100]}...")
                while '\n' in buffer:
                    message_str, buffer = buffer.split('\n', 1)
                    if not message_str.strip(): continue
                    
                    try:
                        message = json.loads(message_str)
                        print(f"[IPC Client] Parsed message: {message}")
                        if self.callback_handler:
                            self.callback_handler(message)
                        else:
                            print("[IPC Client] No callback handler set!")
                    except json.JSONDecodeError:
                        print(f"[IPC Client] Invalid JSON: {message_str}")
            except Exception as e:
                print(f"[IPC Client] Listen error: {e}")
                self.connected = False
                break
        
        if self.client_socket:
            self.client_socket.close()

    def send(self, message):
        if self.connected and self.client_socket:
            try:
                json_msg = json.dumps(message) + '\n'
                self.client_socket.sendall(json_msg.encode('utf-8'))
                print(f"[IPC] Sent: {message}")
                return True
            except Exception as e:
                print(f"[IPC] Send failed: {e}")
                self.connected = False
                return False
        else:
            print(f"[IPC] Not connected, cannot send: {message}")
        return False
        
    def stop(self):
        self.running = False
        if self.client_socket:
            try:
                self.client_socket.close()
            except: pass
