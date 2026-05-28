import os
import hashlib
import shutil
import difflib
import uuid
import datetime

IGNORE_DIRS = {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build'}

def get_file_hash(file_path):
    """Generate SHA256 hash for a given file."""
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        return None
    
    sha256 = hashlib.sha256()
    try:
        with open(file_path, 'rb') as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256.update(byte_block)
        return sha256.hexdigest()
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
            if file == '.svn_metadata.json':
                continue
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, base_path)
            # Use forward slashes for consistency
            rel_path = rel_path.replace("\\", "/")
            file_hash = get_file_hash(full_path)
            if file_hash:
                file_hashes[rel_path] = file_hash
                
    return file_hashes

def detect_changes(current_hashes, previous_hashes):
    """Compares current file hashes with previous revision hashes."""
    added = []
    modified = []
    deleted = []
    
    for file, current_hash in current_hashes.items():
        if file not in previous_hashes:
            added.append(file)
        elif previous_hashes[file] != current_hash:
            modified.append(file)
            
    for file in previous_hashes:
        if file not in current_hashes:
            deleted.append(file)
            
    return added, modified, deleted

def generate_text_diff(old_content, new_content):
    """Generate HTML side-by-side diff."""
    old_lines = old_content.splitlines(keepends=True) if old_content else []
    new_lines = new_content.splitlines(keepends=True) if new_content else []
    
    differ = difflib.HtmlDiff()
    # return the html table
    return differ.make_table(old_lines, new_lines, context=True, numlines=3)

def read_file_content(file_path):
    """Read file content as string, handling encoding."""
    if not os.path.exists(file_path):
        return ""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        # File is binary or different encoding
        return "<binary data>"
    except Exception:
        return ""

def create_revision_snapshot(working_dir, storage_dir, commit_hash, file_list):
    """Copy current files to a new revision storage folder."""
    revision_folder = os.path.join(storage_dir, commit_hash)
    os.makedirs(revision_folder, exist_ok=True)
    
    for file in file_list:
        src = os.path.join(working_dir, file)
        dst = os.path.join(revision_folder, file)
        if os.path.exists(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            
    return revision_folder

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

def write_working_metadata(working_dir, repo_id, working_revision):
    """Write SVN working copy metadata to local folder."""
    path = os.path.join(working_dir, METADATA_FILE)
    import json
    data = {
        "repo_id": repo_id,
        "working_revision": working_revision,
        "last_sync": str(datetime.datetime.now())
    }
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
        return True
    except Exception:
        return False

def detect_update_conflicts(current_hashes, base_hashes, latest_hashes):
    """
    Detect files with conflicts:
    Modified locally AND modified/deleted in repository.
    """
    conflicts = []
    overwrites = [] # Files modified in repo but not modified locally (safe to overwrite)
    
    # Check all files in latest revision
    for file, latest_hash in latest_hashes.items():
        base_hash = base_hashes.get(file)
        current_hash = current_hashes.get(file)
        
        # If file changed in repository compared to base revision
        if latest_hash != base_hash:
            if current_hash != base_hash:
                # File also changed locally -> Conflict!
                conflicts.append(file)
            else:
                # File not changed locally -> Safe to update/overwrite
                overwrites.append(file)
                
    # Check files deleted in latest revision
    for file in base_hashes:
        if file not in latest_hashes:
            current_hash = current_hashes.get(file)
            if current_hash != base_hashes[file]:
                # Deleted in repo but modified locally -> Conflict!
                conflicts.append(file)
                
    return conflicts, overwrites

