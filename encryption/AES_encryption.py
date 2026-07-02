import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

NONCE_BYTES = 12# 96-bit nonce
KEY_BYTES = 32 # AES-256
class DecryptionError(Exception):
    pass

def encrypt_message(session_key: bytes, plaintext: str, associated_data: bytes = b""):
    if len(session_key) != KEY_BYTES:
        raise ValueError(f"session key must be {KEY_BYTES} bytes, got {len(session_key)}")
    
    nonce = os.urandom(NONCE_BYTES)
    aesgcm = AESGCM(session_key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), associated_data)
    return {
        "nonce": nonce.hex(),
        "ciphertext": ciphertext.hex()}

def decrypt_message(session_key: bytes, packet: dict,associated_data: bytes = b""):
    try:
        nonce = bytes.fromhex(packet["nonce"])
        ciphertext = bytes.fromhex(packet["ciphertext"])
    except (KeyError, ValueError) as e:
        raise DecryptionError(f"malformed ciphertext packet: {e}") from e

    aesgcm = AESGCM(session_key)
    try:
        plaintext = aesgcm.decrypt(nonce, ciphertext, associated_data)
    except InvalidTag as e:
        raise DecryptionError("authentication failed") from e
    return plaintext.decode("utf-8")
#end

#اختبار خاص للمطور
if __name__ == "__main__":
    import hashlib

    key = hashlib.sha256(b"shared secret").digest()
    aad = b"ali->moo"

    enc = encrypt_message(key, "hi", aad)
    print("nonce:", enc["nonce"])
    print("ciphertext:", enc["ciphertext"])

    out = decrypt_message(key, enc, aad)
    print("decrypted :", out)
    assert out == "hi"

    # tamper test: flip one byte
    bad = dict(enc)
    flipped = bytearray(bytes.fromhex(bad["ciphertext"]))
    flipped[0] ^= 0x01
    bad["ciphertext"] = flipped.hex()
    try:
        decrypt_message(key, bad, aad)
        print("TAMPER NOT DETECTED!!!")
    except DecryptionError:
        print("tamper correctly rejected")

    try:
        decrypt_message(key, enc, b"ali->salah")
        print("AAD MISMATCH NOT DETECTED")
    except DecryptionError:
        print("wrong recipient binding correctly rejected")
