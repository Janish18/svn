import os
import hashlib
import shutil
import difflib
import uuid
import datetime

IGNORE_DIRS = {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build', 'svn_storage'}

def get_file_hash(file_path):
    """Generate SHA256 hash for a given file, normalizing line endings for text files."""
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        return None
    
    try:
        with open(file_path, 'rb') as f:
            content_bytes = f.read()
        # Check if it is text by decoding
        content_bytes.decode('utf-8')
        # Normalize double carriage returns and other line endings at the binary level
        normalized_bytes = content_bytes.replace(b'\r\r\n', b'\n').replace(b'\r\n', b'\n').replace(b'\r', b'\n')
        sha256 = hashlib.sha256(normalized_bytes)
        return sha256.hexdigest()
    except (UnicodeDecodeError, PermissionError):
        # Fallback to binary mode if it's binary or encoding fails
        sha256 = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256.update(byte_block)
            return sha256.hexdigest()
        except Exception:
            return None
    except Exception:
        return None

def scan_directory(base_path):
    """Scans the directory and returns a dictionary of relative paths and their hashes."""
    file_hashes = {}
    if not os.path.exists(base_path):
        return file_hashes

    for root, dirs, files in os.walk(base_path):
        # Exclude ignored directories
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        
        for file in files:
            if file == '.svn_metadata.json' or file.endswith('.mine'):
                continue
            parts = file.split('.')
            if len(parts) >= 2 and parts[-1].startswith('r') and parts[-1][1:].isdigit():
                continue
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, base_path)
            # Use forward slashes for consistency
            rel_path = rel_path.replace("\\", "/")
            file_hash = get_file_hash(full_path)
            if file_hash:
                file_hashes[rel_path] = file_hash
                
    return file_hashes

def detect_changes(current_hashes, previous_hashes, working_dir=None, storage_dir=None):
    """Compares current file hashes with previous revision hashes."""
    added = []
    modified = []
    deleted = []
    
    for file, current_hash in current_hashes.items():
        if file not in previous_hashes:
            added.append(file)
        elif previous_hashes[file] != current_hash:
            is_truly_modified = True
            
            # If we have dirs, check if only line endings changed
            if working_dir and storage_dir:
                local_file = os.path.normpath(os.path.join(working_dir, file))
                server_hash = previous_hashes[file]
                server_file = os.path.normpath(os.path.join(storage_dir, 'objects', server_hash))
                
                if os.path.exists(local_file) and os.path.exists(server_file):
                    lc = read_file_content(local_file)
                    sc = read_server_file_content(server_file)
                    
                    if lc != "<binary data>" and sc != "<binary data>":
                        lc_norm = lc.replace('\r\n', '\n').replace('\r', '\n')
                        sc_norm = sc.replace('\r\n', '\n').replace('\r', '\n')
                        if lc_norm == sc_norm:
                            is_truly_modified = False
                            
            if is_truly_modified:
                modified.append(file)
            
    for file in previous_hashes:
        if file not in current_hashes:
            deleted.append(file)
            
    return added, modified, deleted

def generate_text_diff(old_content, new_content, from_desc='Old Code', to_desc='New Code'):
    """Generate HTML side-by-side diff."""
    # Normalize line endings to prevent \r from showing up as false changes
    if old_content: old_content = old_content.replace('\r\n', '\n').replace('\r', '\n')
    if new_content: new_content = new_content.replace('\r\n', '\n').replace('\r', '\n')
    
    old_lines = old_content.splitlines(keepends=True) if old_content else []
    new_lines = new_content.splitlines(keepends=True) if new_content else []
    
    differ = difflib.HtmlDiff()
    # return the html table showing the full file, but only highlight actual changes
    return differ.make_table(old_lines, new_lines, fromdesc=from_desc, todesc=to_desc, context=False)

from cryptography.fernet import Fernet
import base64

def get_encryption_cipher():
    secret_key = "super_secret_svn_key_123"
    key_bytes = hashlib.sha256(secret_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)

def encrypt_data(data_bytes):
    cipher = get_encryption_cipher()
    return cipher.encrypt(data_bytes)

def decrypt_data(encrypted_bytes):
    cipher = get_encryption_cipher()
    try:
        return cipher.decrypt(encrypted_bytes)
    except Exception:
        return encrypted_bytes

def read_server_file_content(file_path):
    """Read and decrypt file content from the server storage."""
    if not os.path.exists(file_path):
        return ""
    try:
        with open(file_path, 'rb') as f:
            encrypted_data = f.read()
        decrypted_bytes = decrypt_data(encrypted_data)
        # Check if it is text by decoding first
        decrypted_bytes.decode('utf-8')
        # Normalize double carriage returns and other line endings to LF
        normalized_bytes = decrypted_bytes.replace(b'\r\r\n', b'\n').replace(b'\r\n', b'\n').replace(b'\r', b'\n')
        return normalized_bytes.decode('utf-8')
    except UnicodeDecodeError:
        return "<binary data>"
    except Exception:
        return ""

def restore_file_from_objects(src_encrypted_path, dst_plaintext_path):
    """Decrypts file from server objects directory and writes it to the local workspace."""
    if os.path.exists(src_encrypted_path):
        with open(src_encrypted_path, 'rb') as f:
            encrypted_bytes = f.read()
        decrypted_bytes = decrypt_data(encrypted_bytes)
        os.makedirs(os.path.dirname(dst_plaintext_path), exist_ok=True)
        with open(dst_plaintext_path, 'wb') as f:
            f.write(decrypted_bytes)

def encrypt_text(text):
    if not text:
        return ""
    try:
        return encrypt_data(text.encode('utf-8')).decode('utf-8')
    except Exception:
        return text

def decrypt_text(encrypted_text):
    if not encrypted_text:
        return ""
    try:
        if isinstance(encrypted_text, str) and encrypted_text.startswith('gAAAA'):
            return decrypt_data(encrypted_text.encode('utf-8')).decode('utf-8')
        return encrypted_text
    except Exception:
        return encrypted_text

def read_file_content(file_path):
    """Read file content as string, handling encoding and normalizing line endings."""
    if not os.path.exists(file_path):
        return ""
    try:
        with open(file_path, 'rb') as f:
            content_bytes = f.read()
        # Normalize line endings
        normalized_bytes = content_bytes.replace(b'\r\r\n', b'\n').replace(b'\r\n', b'\n').replace(b'\r', b'\n')
        return normalized_bytes.decode('utf-8')
    except UnicodeDecodeError:
        # File is binary or different encoding
        return "<binary data>"
    except Exception:
        return ""

def store_files_in_objects(working_dir, storage_dir, file_list):
    """Store files in content-addressable storage on the server under their content hash."""
    objects_dir = os.path.join(storage_dir, 'objects')
    os.makedirs(objects_dir, exist_ok=True)
    
    for file in file_list:
        src = os.path.normpath(os.path.join(working_dir, file))
        if os.path.exists(src) and os.path.isfile(src):
            file_hash = get_file_hash(src)
            if file_hash:
                dst = os.path.normpath(os.path.join(objects_dir, file_hash))
                if not os.path.exists(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(src, 'rb') as f:
                        content = f.read()
                    encrypted = encrypt_data(content)
                    with open(dst, 'wb') as f:
                        f.write(encrypted)
    return objects_dir

METADATA_FILE = '.svn_metadata.json'

def read_working_metadata(working_dir):
    """Read SVN working copy metadata from local folder."""
    path = os.path.join(working_dir, METADATA_FILE)
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r') as f:
            import json
            return json.load(f)
    except Exception:
        return None

def write_working_metadata(working_dir, repo_id, working_revision, current_branch="main", merging_from_id=None):
    """Write SVN working copy metadata to local folder."""
    path = os.path.join(working_dir, METADATA_FILE)
    import json
    data = {
        "repo_id": repo_id,
        "working_revision": working_revision,
        "current_branch": current_branch,
        "last_sync": str(datetime.datetime.now())
    }
    if merging_from_id:
        data["merging_from_id"] = merging_from_id
        
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
        return True
    except Exception:
        return False

def detect_update_conflicts(current_hashes, base_hashes, latest_hashes):
    """
    Detect files with conflicts:
    Modified locally AND differs from the latest repository version.
    """
    conflicts = []
    overwrites = [] # Files safe to overwrite (not modified locally, or same as server)
    
    # Check all files in latest revision
    for file, latest_hash in latest_hashes.items():
        base_hash = base_hashes.get(file)
        current_hash = current_hashes.get(file)
        
        # Has the user modified the file locally?
        if current_hash != base_hash:
            # If it's different from the server's latest version, it's a conflict!
            if current_hash != latest_hash:
                conflicts.append(file)
        else:
            # Not modified locally. Safe to update/overwrite
            overwrites.append(file)
                
    # Check files deleted in latest revision
    for file in base_hashes:
        if file not in latest_hashes:
            current_hash = current_hashes.get(file)
            if current_hash != base_hashes.get(file):
                # Deleted in repo but modified locally -> Conflict!
                conflicts.append(file)
                
    return conflicts, overwrites

def _check_conflict(e1, e2):
    i1, i2 = e1['i1'], e1['i2']
    j1, j2 = e2['i1'], e2['i2']
    
    if i1 == j1 and i2 == j2:
        return e1['lines'] != e2['lines']
        
    if i1 < i2 and j1 < j2:
        if max(i1, j1) < min(i2, j2):
            return True
    elif i1 == i2 and j1 < j2:
        if j1 < i1 < j2:
            return True
    elif j1 == j2 and i1 < i2:
        if i1 < j1 < i2:
            return True
    return False

def merge3(base_text, mine_text, theirs_text, latest_rev="NEW"):
    """
    Performs a 2-way diff between local (mine) and server (theirs) 
    and injects conflict markers for ANY differences, as requested by the user.
    """
    if mine_text: mine_text = mine_text.replace('\r\n', '\n').replace('\r', '\n')
    if theirs_text: theirs_text = theirs_text.replace('\r\n', '\n').replace('\r', '\n')
    
    if mine_text == theirs_text:
        return mine_text, False
        
    mine_lines = mine_text.splitlines(keepends=True) if mine_text else []
    theirs_lines = theirs_text.splitlines(keepends=True) if theirs_text else []
    
    import difflib
    sm = difflib.SequenceMatcher(None, theirs_lines, mine_lines)
    
    res_lines = []
    has_conflict = False
    
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            res_lines.extend(theirs_lines[i1:i2])
        else:
            has_conflict = True
            res_lines.append("<<<<<<< mine as my code\n")
            mine_chunk = mine_lines[j1:j2]
            res_lines.extend(mine_chunk)
            if mine_chunk and not mine_chunk[-1].endswith('\n'): res_lines.append('\n')
            
            res_lines.append("=======\n")
            theirs_chunk = theirs_lines[i1:i2]
            res_lines.extend(theirs_chunk)
            if theirs_chunk and not theirs_chunk[-1].endswith('\n'): res_lines.append('\n')
            
            res_lines.append(">>>>>>> their as server code\n")
            
    return "".join(res_lines), has_conflict
