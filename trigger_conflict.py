import os
import json
import datetime
import pymysql
import hashlib
from pymysql.cursors import DictCursor

# DB configuration from config.py
DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = "Janish@123"
DB_NAME = "svn_desktop"

def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        db=DB_NAME,
        cursorclass=DictCursor
    )

def main():
    print("Connecting to database...")
    db = get_db_connection()
    cursor = db.cursor()
    
    # Get first user
    cursor.execute("SELECT id FROM users LIMIT 1")
    user = cursor.fetchone()
    if not user:
        print("Error: No users found in database.")
        return
    user_id = user['id']
    
    # Get the latest repository
    cursor.execute("SELECT * FROM repositories ORDER BY id DESC LIMIT 1")
    repo = cursor.fetchone()
    if not repo:
        print("Error: No repositories found.")
        return
        
    repo_id = repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    print(f"Using repository: {repo['repo_name']} (ID: {repo_id})")
    
    os.makedirs(working_dir, exist_ok=True)
    os.makedirs(os.path.join(storage_dir, 'objects'), exist_ok=True)
    
    # Get next revision numbers
    cursor.execute("SELECT revision_number FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
    latest = cursor.fetchone()
    base_rev = latest['revision_number'] + 1 if latest else 1
    server_rev = base_rev + 1
    
    file_name = "test_file.txt"
    local_file_path = os.path.normpath(os.path.join(working_dir, file_name))
    
    # Get old hash if the file existed previously
    cursor.execute("SELECT new_hash FROM revisions r JOIN commits c ON r.commit_id = c.id WHERE c.repo_id = %s AND r.file_name = %s ORDER BY c.revision_number DESC LIMIT 1", (repo_id, file_name))
    prev_rev = cursor.fetchone()
    prev_hash = prev_rev['new_hash'] if prev_rev else None
    
    def get_hash(text): return hashlib.sha256(text.encode('utf-8')).hexdigest()
    from svn_core import encrypt_data, write_working_metadata
    
    # 1. Setup base file (Base Revision)
    base_content = f"Line 1: Original base content (Run {base_rev})\nLine 2: Common base content\n"
    with open(local_file_path, 'w', encoding='utf-8') as f: f.write(base_content)
    base_hash = get_hash(base_content)
    with open(os.path.join(storage_dir, 'objects', base_hash), 'wb') as f: f.write(encrypt_data(base_content.encode('utf-8')))
        
    commit_hash_1 = get_hash(f"commit_{base_rev}_{datetime.datetime.now()}")
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
        (repo_id, base_rev, f"Base file for conflict demo (Rev {base_rev})", commit_hash_1, user_id))
    db.commit()
    commit_1_id = cursor.lastrowid
    
    cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_1_id, file_name, prev_hash, base_hash, 'Modified' if prev_hash else 'Added', file_name))
    db.commit()
    print(f"Committed Base Revision {base_rev} on server.")
    
    # 2. Server makes a change (Server Revision)
    server_content = f"Line 1: Server edited this line in Rev {server_rev}!\nLine 2: Common base content\n"
    server_hash = get_hash(server_content)
    with open(os.path.join(storage_dir, 'objects', server_hash), 'wb') as f: f.write(encrypt_data(server_content.encode('utf-8')))
        
    commit_hash_2 = get_hash(f"commit_{server_rev}_{datetime.datetime.now()}")
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
        (repo_id, server_rev, f"Server update on conflict demo (Rev {server_rev})", commit_hash_2, user_id))
    db.commit()
    commit_2_id = cursor.lastrowid
    
    cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_2_id, file_name, base_hash, server_hash, 'Modified', file_name))
    db.commit()
    print(f"Committed Server Change Revision {server_rev} on server.")
    
    # 3. Client makes a local change BEFORE pulling
    local_content = f"Line 1: Local edited this line!\nLine 2: Common base content\n"
    with open(local_file_path, 'w', encoding='utf-8') as f: f.write(local_content)
        
    # Write client metadata to the BASE revision so client is out-of-date and triggers conflict!
    write_working_metadata(working_dir, repo_id, base_rev)
    print(f"Configured client working copy at Revision {base_rev} with modified local content.")
    
    print("\n" + "="*60)
    print("CONFLICT SUCCESSFULLY SETUP!")
    print("="*60)
    print("1. Go to the web dashboard and open the repository.")
    print("2. Click the 'PULL' button.")
    print("3. You will get a conflict!")
    print("="*60)

if __name__ == '__main__':
    main()
