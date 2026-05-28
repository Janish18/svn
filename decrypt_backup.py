import os
import zipfile
import argparse
from cryptography.fernet import Fernet
import base64
import hashlib

def get_encryption_cipher():
    secret_key = "super_secret_svn_key_123"
    key_bytes = hashlib.sha256(secret_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)

def decrypt_data(encrypted_bytes):
    cipher = get_encryption_cipher()
    try:
        return cipher.decrypt(encrypted_bytes)
    except Exception as e:
        print(f"Warning: Decryption failed - {e}")
        return encrypted_bytes

def decrypt_backup(zip_path, extract_to):
    """
    Reads an encrypted SVN backup zip file, decrypts each file inside,
    and extracts them to the specified directory.
    """
    if not os.path.exists(zip_path):
        print(f"Error: Zip file {zip_path} not found.")
        return

    os.makedirs(extract_to, exist_ok=True)
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as zipf:
            for file_info in zipf.infolist():
                encrypted_content = zipf.read(file_info.filename)
                
                print(f"Decrypting {file_info.filename}...")
                decrypted_content = decrypt_data(encrypted_content)
                
                out_path = os.path.join(extract_to, file_info.filename)
                os.makedirs(os.path.dirname(out_path), exist_ok=True)
                
                with open(out_path, 'wb') as f:
                    f.write(decrypted_content)
                    
        print(f"\nSuccessfully decrypted backup to: {os.path.abspath(extract_to)}")
    except Exception as e:
        print(f"Error reading zip file: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Decrypt an SVN secure backup zip file.")
    parser.add_argument("zip_file", help="Path to the encrypted backup zip file")
    parser.add_argument("output_dir", help="Directory to extract the decrypted files to")
    
    args = parser.parse_args()
    decrypt_backup(args.zip_file, args.output_dir)
