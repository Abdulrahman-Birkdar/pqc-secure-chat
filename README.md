# Post-Quantum Secure Chat System

A secure client/server chat application with end-to-end encryption based on
NIST-standardized post-quantum cryptography (PQC).

---

## Overview

The server only relays encrypted packets between clients and cannot read their
contents (a "blind" relay). All cryptographic operations happen on the client
side, and every pair of clients derives its own independent session key, so the
compromise of one conversation never affects the others.

## Cryptography

| Purpose | Algorithm |
|---------|-----------|
| Key exchange | ML-KEM-512 (Kyber) |
| Digital signatures | ML-DSA-44 (Dilithium) |
| Key derivation | HKDF (SHA-256) |
| Message encryption | AES-256-GCM |

## Requirements

- Python 3.8+
- The packages listed in `requirements.txt`
- liboqs (installed together with liboqs-python)

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/USERNAME/REPO.git
cd REPO

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# 1. Start the server
python server.py

# 2. Start a client (in a separate terminal, once per user)
python PQChat.py
```

Enter a username, the server IP and port, then start chatting.

## Project Structure

```
.
├── server.py              # Blind relay server
├── PQChat.py          # Client logic + Tkinter GUI
├── recvAll.py             # Message framing (length-prefixed JSON)
└── encryption/
    ├── KEM.py             # Key generation, signing, encapsulation, HKDF
    └── AES_encryption.py  # AES-256-GCM encryption / decryption
```

## How It Works

1. Each client generates a Kyber key pair (key exchange) and a Dilithium key
   pair (signing).
2. Clients exchange their signed public keys through the server and verify each
   other's signatures.
3. The initiator (smaller username) encapsulates a shared secret with the peer's
   public key and sends the ciphertext; the peer decapsulates it with its private
   key. Both derive the same AES-256 session key via HKDF.
4. Messages are encrypted with AES-256-GCM, with each message bound to its sender
   and recipient through Additional Authenticated Data (AAD).
5. The server routes packets by their `to` field without ever reading the
   encrypted content.

## Note

This project is an academic proof-of-concept intended for educational and
research purposes. The digital-signature component demonstrates authentication
but is not backed by a trusted third party (PKI) in its current form.

## License & Acknowledgments

This project is released under the MIT License (see LICENSE file).

It builds on the following open-source libraries:
- Open Quantum Safe (liboqs / liboqs-python) — MIT License
- cryptography — Apache 2.0 / BSD License

The post-quantum algorithms (ML-KEM / Kyber, ML-DSA / Dilithium) are
NIST-standardized. This project is an academic proof-of-concept.