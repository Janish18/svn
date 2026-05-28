import os
import json
import hashlib
import datetime
import urllib.request
from app import app, mysql

def get_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

with app.test_client() as client:
    with app.app_context():
        # 1. Login
        client.post('/login', data={'username': 'testuser', 'password': 'testpassword'})
        print("Logged in as testuser")

        # 2. Create a brand new clean repository
        import uuid
        repo_name = f"Clean_Test_Repo_{str(uuid.uuid4())[:4]}"
        working_dir = os.path.abspath(f"test_workspaces/{repo_name}")
        os.makedirs(working_dir, exist_ok=True)
        
        res = client.post('/create_repository', data={'repo_name': repo_name, 'repo_path': working_dir})
        repo_id = res.get_json()['repo_id']
        print(f"Created fresh repository '{repo_name}' (ID: {repo_id}) at {working_dir}")

        # 3. Simulate Server Commits directly in DB (like a colleague pushed)
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT storage_path FROM repositories WHERE id = %s", (repo_id,))
        storage_dir = cursor.fetchone()['storage_path']
        objects_dir = os.path.join(storage_dir, 'objects')
        os.makedirs(objects_dir, exist_ok=True)
        
        file_name = "demo.txt"
        local_file_path = os.path.join(working_dir, file_name)
        
        from svn_core import encrypt_data, write_working_metadata
        
        # Revision 1 (Base)
        base_content = "Line 1: Original base content\nLine 2: Common base content\n"
        base_hash = get_hash(base_content)
        with open(os.path.join(objects_dir, base_hash), 'wb') as f: f.write(encrypt_data(base_content.encode('utf-8')))
        
        cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                       (repo_id, 1, "Base", get_hash("c1"), 1))
        c1_id = cursor.lastrowid
        cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                       (c1_id, file_name, None, base_hash, 'Added', file_name))
        
        # Revision 2 (Server Update)
        server_content = "Line 1: SERVER edited this line!\nLine 2: Common base content\n"
        server_hash = get_hash(server_content)
        with open(os.path.join(objects_dir, server_hash), 'wb') as f: f.write(encrypt_data(server_content.encode('utf-8')))
        
        cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                       (repo_id, 2, "Server update", get_hash("c2"), 1))
        c2_id = cursor.lastrowid
        cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                       (c2_id, file_name, base_hash, server_hash, 'Modified', file_name))
        mysql.connection.commit()

        # 4. Client writes local conflicting change and sets working revision to 1
        local_content = "Line 1: LOCAL edited this line!\nLine 2: Common base content\n"
        with open(local_file_path, 'w', encoding='utf-8') as f: f.write(local_content)
        write_working_metadata(working_dir, repo_id, 1)
        print("Setup client at Revision 1 with a local conflicting change.")

        # 5. Trigger Pull
        print("\nTriggering Pull...")
        res = client.post('/pull', json={'repo_id': repo_id})
        pull_data = res.get_json()
        print(f"Pull result success: {pull_data['success']}")
        print(f"Affected files: {pull_data.get('affected_files', [])}")
        
        has_conflict = any(f.get('status') == 'C' for f in pull_data.get('affected_files', []))
        
        if has_conflict:
            print("\nSUCCESS! Conflict detected. Reading the generated conflict file from disk AFTER completed pull:")
            with open(local_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                print("=" * 50)
                print(content)
                print("=" * 50)
                
            if "<<<<<<< mine as my code" in content and ">>>>>>> their as server code" in content:
                print("[PASS] SUCCESS! The markers are correctly labeled 'mine as my code' and 'their as server code'")
            else:
                print("[FAIL] Markers were not found as expected.")
        else:
            print("\n❌ FAIL! Expected a conflict but got none.")
            with open(local_file_path, 'r', encoding='utf-8') as f:
                print("File content:")
                print(f.read())
