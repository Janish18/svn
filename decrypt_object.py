import os
import argparse
from cryptography.fernet import Fernet
import base64
import hashlib

def get_encryption_cipher():
    secret_key = "super_secret_svn_key_123"
    key_bytes = hashlib.sha256(secret_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)

def decrypt_storage_object(input_file, output_file):
    """
    Reads an encrypted SVN storage object (from .svn_storage/objects/)
    and decrypts it into a readable text file.
    """
    if not os.path.exists(input_file):
        print(f"Error: Storage file {input_file} not found.")
        return

    try:
        with open(input_file, 'rb') as f:
            encrypted_bytes = f.read()

        cipher = get_encryption_cipher()
        decrypted_bytes = cipher.decrypt(encrypted_bytes)

        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, 'wb') as f:
            f.write(decrypted_bytes)
            
        print(f"\nSuccessfully decrypted storage object to: {os.path.abspath(output_file)}")
        print("You can now open this file to read the original source code.")
        
    except Exception as e:
        print(f"Error decrypting file: {e}")
        print("Are you sure this is a valid SVN storage object encrypted with the current key?")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Decrypt an individual SVN storage object file.")
    parser.add_argument("input_file", help="Path to the encrypted object file in .svn_storage/objects/")
    parser.add_argument("output_file", help="Path to save the readable decrypted file (e.g. output.txt)")
    
    args = parser.parse_args()
    decrypt_storage_object(args.input_file, args.output_file)
