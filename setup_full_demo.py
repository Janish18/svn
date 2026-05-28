import os
import hashlib
import pymysql
import uuid
from svn_core import encrypt_data, write_working_metadata
from werkzeug.security import generate_password_hash

def get_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def main():
    print("Connecting to DB...")
    db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    cursor = db.cursor()
    
    print("Setting up user...")
    cursor.execute("SELECT id FROM users WHERE username = 'testuser'")
    user = cursor.fetchone()
    if not user:
        hashed_pw = generate_password_hash("testpassword")
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", ("testuser", hashed_pw))
        user_id = cursor.lastrowid
    else:
        user_id = user['id']
        
    print("Setting up repository...")
    repo_name = "Final Pull Demo"
    target_path = r"d:\v_labs _imporatant_file\svn\test_project"
    storage_path = os.path.join(target_path, ".svn_storage")
    os.makedirs(storage_path, exist_ok=True)
    objects_dir = os.path.join(storage_path, "objects")
    os.makedirs(objects_dir, exist_ok=True)
    
    cursor.execute("INSERT INTO repositories (repo_name, repo_path, storage_path, created_by) VALUES (%s, %s, %s, %s)", 
                   (repo_name, target_path, storage_path, user_id))
    repo_id = cursor.lastrowid
    
    print("Creating Revision 1 (Base)...")
    base_content = "Line 1: Hello World\nLine 2: This is common base content.\nLine 3: End of file.\n"
    base_hash = get_hash(base_content)
    with open(os.path.join(objects_dir, base_hash), 'wb') as f:
        f.write(encrypt_data(base_content.encode('utf-8')))
        
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                   (repo_id, 1, "Initial Base Content", get_hash("rev1"), user_id))
    commit1_id = cursor.lastrowid
    cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                   (commit1_id, "demo_file.txt", None, base_hash, "added", "demo_file.txt"))
                   
    print("Creating Revision 2 (Server Update)...")
    server_content = "SERVER UPDATE: Top of the file changed!\nLine 2: This is common base content.\nLine 3: End of file.\n"
    server_hash = get_hash(server_content)
    with open(os.path.join(objects_dir, server_hash), 'wb') as f:
        f.write(encrypt_data(server_content.encode('utf-8')))
        
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                   (repo_id, 2, "Server incoming change", get_hash("rev2"), user_id))
    commit2_id = cursor.lastrowid
    cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                   (commit2_id, "demo_file.txt", base_hash, server_hash, "Modified", "demo_file.txt"))
                   
    print("Configuring local workspace to Revision 1...")
    # Put the base content in the local file
    with open(os.path.join(target_path, "demo_file.txt"), 'w', encoding='utf-8') as f:
        f.write(base_content)
        
    write_working_metadata(target_path, repo_id, 1)
    
    print("\n--- SETUP COMPLETE ---")
    print(f"Demo Repository created with ID {repo_id}!")
    print("Local workspace is on Revision 1. Server is on Revision 2.")
    print("Please refresh the web dashboard, open 'Final Pull Demo', and click PULL!")

if __name__ == '__main__':
    main()
