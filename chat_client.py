import socket
import threading
import encryption.KEM as key
import encryption.AES_encryption as crypto_aes
from recvAll import send_json, recv_json


class ChatClient:
    def __init__(self, server_ip, port, username,
                 on_message, on_status=None):
        self.server_ip = server_ip
        self.port = port
        self.username = username
        self.on_message = on_message
        self.on_status = on_status or (lambda *_: None)

        self.public_key, self.private_key = key.generate_keys()
        self.sign_public, self.sign_private = key.generate_signing_keys()
        self.session_keys = {}# peer username -> session_key
        self.verified_sign_keys = {}# peer username -> sign_public_key

        self.sock = None
        self.running = False

    def _status(self, text):
        self.on_status(text)

    def is_initiator(self, peer):
        return self.username < peer

    # Additional Authenticated Data
    def aad_for(self, sender, recipient):
        return f"{sender}->{recipient}".encode("utf-8")

    def connect(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((self.server_ip, self.port))

        send_json(self.sock, {
            "type": "register",
            "from": self.username,
        })

        data_to_sign = self.public_key + self.username.encode("utf-8")
        signature = key.sign_data(data_to_sign, self.sign_private)
        send_json(self.sock, {
            "type": "public_key_packet",
            "from": self.username,
            "public_key": self.public_key.hex(),
            "signature": signature.hex(),
            "sign_public_key": self.sign_public.hex(),
        })

        self.running = True
        threading.Thread(target=self.receive_loop, daemon=True).start()

    def close(self):
        self.running = False
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self.sock.close()
            except Exception:
                pass

    def handle_public_key(self, packet):
        sender = packet.get("from")
        if sender == self.username or sender in self.session_keys:
            return

        received_public_key = bytes.fromhex(packet.get("public_key"))
        signature = bytes.fromhex(packet.get("signature"))
        sign_public_key = bytes.fromhex(packet.get("sign_public_key"))

        data_to_verify = received_public_key + sender.encode("utf-8")
        if not key.verify_signature(data_to_verify, signature, sign_public_key):
            self._status(f"SIGNATURE INVALID from {sender}")
            return
        self.verified_sign_keys[sender] = sign_public_key

        if self.is_initiator(sender):
            received_public_key_hex = packet.get("public_key")
            ciphertext, s_key = key.create_shared_secret(received_public_key_hex)
            self.session_keys[sender] = s_key
            send_json(self.sock, {
                "type": "session_key_packet",
                "from": self.username,
                "to": sender,
                "session_key_ciphertext": ciphertext.hex(),
            })
            self._status(f"session key created and sent to: {sender}")

    def handle_session_key(self, packet):
        sender = packet.get("from")
        if sender == self.username or sender in self.session_keys:
            return
        if sender not in self.verified_sign_keys:
            self._status(f"session key from UNVERIFIED {sender}")
            return

        ciphertext = packet.get("session_key_ciphertext")
        try:
            s_key = key.decrypt_secret(ciphertext, self.private_key)
            self.session_keys[sender] = s_key
            self._status(f"session key created with {sender}")
        except Exception as e:
            self._status(f"failed to decrypt session key from {sender}: {e}")

    def handle_encrypted_message(self, packet):
        sender = packet.get("from")
        s_key = self.session_keys.get(sender)
        if s_key is None:
            self._status(f"encrypted message from {sender} but no session key yet")
            return
        try:
            plaintext = crypto_aes.decrypt_message(
                s_key, packet, self.aad_for(sender, self.username)
            )
            self.on_message(sender, plaintext)
        except crypto_aes.DecryptionError as e:
            self._status(f"failed message from {sender}: {e}")

    def send_message(self, message):
        if not self.session_keys:
            self._status("no secure session yet")
            return False
        for peer, s_key in list(self.session_keys.items()):
            enc = crypto_aes.encrypt_message(
                s_key, message, self.aad_for(self.username, peer)
            )
            send_json(self.sock, {
                "type": "encrypted_message",
                "from": self.username,
                "to": peer,
                "nonce": enc["nonce"],
                "ciphertext": enc["ciphertext"],
            })
        return True
    
    def receive_loop(self):
        while self.running:
            try:
                packet = recv_json(self.sock)
                if packet is None:
                    self._status("[disconnected from server]")
                    break
            except (ConnectionResetError, ConnectionAbortedError, OSError) as e:
                self._status(f"[disconnected from server]: {e}")
                break
            try:
                ptype = packet.get("type")
                if ptype == "public_key_packet":
                    self.handle_public_key(packet)
                elif ptype == "session_key_packet":
                    self.handle_session_key(packet)
                elif ptype == "encrypted_message":
                    self.handle_encrypted_message(packet)
            except Exception as e:
                self._status(f"[error receiving]: {e}")
                continue
        self.running = False