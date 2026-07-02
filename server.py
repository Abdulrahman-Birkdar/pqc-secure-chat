import socket
import threading
from recvAll import send_json, recv_json

clients = {}
public_keys = {}
lock = threading.Lock()

def get_ip_local():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        sock.close()
port = 8181

def send_to(target, packet):
    with lock:
        sock = clients.get(target)
    if sock is None:
        print(f"target '{target}' not connected")
        return
    try:
        send_json(sock, packet)
    except Exception as e:
        print(f"could not send to {target}: {e}")

def broadcast(sender, packet):
    with lock:
        for name, sock in clients.items():
            if name != sender:
                try:
                    send_json(sock, packet)
                except Exception as e:
                    print(f"could not broadcast to {name}: {e}")

def handle_client(sock, addr):
    username = None
    try:
        while True:
            packet = recv_json(sock)
            if packet is None:
                break
            ptype = packet.get("type")

            if ptype == "register":
                username = packet.get("from")
                with lock:
                    clients[username] = sock
                    cached = list(public_keys.items())
                print(f"registered {username}")
                for name, public_key_packet in cached:
                    if name != username:
                        send_json(sock, public_key_packet)

            elif ptype == "public_key_packet":
                sender = packet.get("from")
                with lock:
                    public_keys[sender] = packet
                print(f"sending public key from {sender}")
                broadcast(sender, packet)

            elif ptype == "session_key_packet":
                print(f"session key from:{packet.get('from')} to: {packet.get('to')}")
                send_to(packet.get("to"), packet)

            elif ptype == "encrypted_message":
                send_to(packet.get("to"), packet)

    except Exception as e:
        print(f"error with {addr}: {e}")
    finally:
        if username:
            with lock:
                clients.pop(username, None)
                public_keys.pop(username, None)
            print(f"{username} disconnected")
        sock.close()

def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("", port))
    server.listen()
    print(f"server running on {get_ip_local()}:{port}")
    while True:
        sock, addr = server.accept()
        threading.Thread(target=handle_client, args=(sock, addr), daemon=True).start()

if __name__ == "__main__":
    main()