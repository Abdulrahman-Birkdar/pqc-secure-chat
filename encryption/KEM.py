import oqs
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ALG = "ML-KEM-512"
S_ALG = "ML-DSA-44"

# Creating a public key and a private key using Kyber512 encapsulation
def generate_keys():
    kem = oqs.KeyEncapsulation(ALG)
    public_key = kem.generate_keypair()  
    private_key = kem.export_secret_key() 
    return public_key, private_key

# Creating a public key and a private key using Dilithium
def generate_signing_keys():
    sig = oqs.Signature(S_ALG)
    public_key = sig.generate_keypair()
    private_key = sig.export_secret_key()
    return public_key, private_key

# Create sesssion key
def create_session_key(shared_secret):
    session_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
    ).derive(shared_secret)
    return session_key

# Craeting shared secret and Encrypt it and session key
def create_shared_secret(received_public_key_hex):
    received_public_key = bytes.fromhex(received_public_key_hex)
    with oqs.KeyEncapsulation(ALG) as kem_client:
        ciphertext, shared_secret = kem_client.encap_secret(received_public_key)
    session_key = create_session_key(shared_secret)
    return ciphertext, session_key

# using signature on data using private key
def sign_data(data_bytes, signing_private_key):
    with oqs.Signature(S_ALG, secret_key=signing_private_key) as signer:
        signature = signer.sign(data_bytes)
    return signature

# verify signatur using public key
def verify_signature(data_bytes, signature, signing_public_key):
    with oqs.Signature(S_ALG) as verifier:
        return verifier.verify(data_bytes, signature, signing_public_key)

# Decrypt 
def decrypt_secret(received_ciphertext_hex, private_key_bytes):
    received_ciphertext = bytes.fromhex(received_ciphertext_hex)
    with oqs.KeyEncapsulation(ALG, secret_key = private_key_bytes) as kem_server:
        decrypted_secret = kem_server.decap_secret(received_ciphertext)
    shared_secret = decrypted_secret
    session_key = create_session_key(shared_secret)
    return session_key

#اختبار خاص للمطورين
if __name__ == "__main__":
    ali_public, ali_private = generate_keys()
    print("[1]keypair generated")

    ciphertext, moo_session = create_shared_secret(ali_public.hex())
    print("[2]moo have a session key")

    ali_session = decrypt_secret(ciphertext.hex(), ali_private)
    print("[3]ali have a session key")

    assert moo_session == ali_session, "session keys DO NOT match"
    print("keys match")

    assert len(moo_session) == 32, "session key is not 32 bytes"
    print("session key is 32 bytes")

    salah_public, salah_private = generate_keys()
    eve_session = decrypt_secret(ciphertext.hex(), salah_private)
    assert eve_session != moo_session, "wrong key still matched"
    print("wrong private key gives a different key")