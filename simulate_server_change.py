import os
import hashlib
import pymysql
from svn_core import encrypt_data

def get_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def main():
    try:
        db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
    except Exception as e:
        print("Could not connect to MySQL:", e)
        return
        
    cursor = db.cursor()
    
    # We specifically target the test_project repository, and grab the NEWEST one matching the path
    target_path = r"d:\v_labs _imporatant_file\svn\test_project"
    cursor.execute("SELECT id, repo_path, storage_path FROM repositories WHERE repo_path = %s ORDER BY id DESC LIMIT 1", (target_path,))
    repo = cursor.fetchone()
    
    if not repo:
        print("Test project repository not found.")
        return
        
    repo_id = repo['id']
    storage_path = repo['storage_path']
    print(f"Targeting active repo ID: {repo_id}")
    
    # 1. Get current latest revision
    cursor.execute("SELECT revision_number FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
    last_commit = cursor.fetchone()
    next_rev = (last_commit['revision_number'] + 1) if last_commit else 1
    
    # 2. Create a fake server-side update for demo_file.txt
    new_content = "This line was added directly to the server by a colleague!\nLine 2: This is common base content.\nHello SVN!\n"
    new_hash = get_hash(new_content)
    
    # Store in server objects
    objects_dir = os.path.join(storage_path, 'objects')
    os.makedirs(objects_dir, exist_ok=True)
    with open(os.path.join(objects_dir, new_hash), 'wb') as f:
        f.write(encrypt_data(new_content.encode('utf-8')))
        
    # 3. Insert commit
    cursor.execute(
        "INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
        (repo_id, next_rev, "Simulated colleague commit for web UI demo", get_hash(f"sim_{next_rev}"), 1)
    )
    db.commit()
    commit_id = cursor.lastrowid
    
    # Insert revision record
    cursor.execute(
        "INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_id, "demo_file.txt", "unknown", new_hash, 'Modified', "demo_file.txt")
    )
    db.commit()
    
    print(f"Successfully simulated a server change in repo {repo_id}! The server is now at Revision {next_rev}.")

if __name__ == '__main__':
    main()
