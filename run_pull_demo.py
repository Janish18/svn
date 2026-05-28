import os
import shutil
import hashlib
import json
import datetime
import pymysql
from config import Config
from local_db_emulator import LocalDBConnection
from svn_core import (scan_directory, detect_changes, get_file_hash, 
                       store_files_in_objects, read_file_content, generate_text_diff,
                       read_working_metadata, write_working_metadata, detect_update_conflicts,
                       read_server_file_content, restore_file_from_objects,
                       encrypt_text, decrypt_text, merge3, encrypt_data)

# Setup colors for console output
GREEN = "\033[92m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"
BOLD = "\033[1m"

def print_header(title):
    print(f"\n{BOLD}{CYAN}{'='*60}\n{title.center(60)}\n{'='*60}{RESET}")

def print_step(num, title):
    print(f"\n{BOLD}{YELLOW}Step {num}: {title}{RESET}")

def main():
    print_header("SVN PULL STEP-BY-STEP DEMO & TUTORIAL")
    print("This script will demonstrate the 4 major phases of an SVN Pull:")
    print(f" 1. {BOLD}Download latest repository changes{RESET}")
    print(f" 2. {BOLD}Update your local working folder{RESET}")
    print(f" 3. {BOLD}Merge non-conflicting changes{RESET}")
    print(f" 4. {BOLD}Sync your project with server{RESET}")

    # 1. Establish database connection
    try:
        db = pymysql.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True
        )
        db_mode = "MySQL Database Server"
    except Exception:
        db = LocalDBConnection()
        db_mode = "Local JSON DB Emulator (local_db.json)"

    print(f"\nConnected to: {BOLD}{GREEN}{db_mode}{RESET}")
    cursor = db.cursor()

    # 2. Ensure test user exists
    cursor.execute("SELECT * FROM users LIMIT 1")
    user = cursor.fetchone()
    if not user:
        # Create default test user
        from werkzeug.security import generate_password_hash
        hashed_pw = generate_password_hash("testpassword")
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", ("testuser", hashed_pw))
        if hasattr(db, 'commit'): db.commit()
        cursor.execute("SELECT * FROM users LIMIT 1")
        user = cursor.fetchone()

    user_id = user['id']

    # 3. Create or clean up a demo repository
    repo_name = "SVN Pull Demo"
    demo_base_path = r"d:\v_labs _imporatant_file\svn\test_project"
    demo_storage_path = os.path.join(demo_base_path, ".svn_storage")

    os.makedirs(demo_base_path, exist_ok=True)
    os.makedirs(demo_storage_path, exist_ok=True)

    # Insert repository record if not exists
    cursor.execute("SELECT * FROM repositories WHERE repo_name = %s", (repo_name,))
    repo = cursor.fetchone()
    if not repo:
        cursor.execute(
            "INSERT INTO repositories (repo_name, repo_path, storage_path, created_by) VALUES (%s, %s, %s, %s)",
            (repo_name, demo_base_path, demo_storage_path, user_id)
        )
        if hasattr(db, 'commit'): db.commit()
        repo_id = cursor.lastrowid
    else:
        repo_id = repo['id']

    print(f"Demo Repository: {BOLD}{repo_name} (ID: {repo_id}){RESET}")
    print(f"Local Working Folder: {BOLD}{demo_base_path}{RESET}")
    print(f"Server Storage Folder: {BOLD}{demo_storage_path}{RESET}")

    # Helper function to insert commits and revisions
    def get_hash(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def get_commit_hashes(commit_id):
        cursor.execute("SELECT file_name, new_hash, change_type FROM revisions WHERE commit_id = %s", (commit_id,))
        revs = cursor.fetchall()
        file_hashes = {}
        for r in revs:
            if r['change_type'] == 'deleted':
                file_hashes.pop(r['file_name'], None)
            else:
                file_hashes[r['file_name']] = r['new_hash']
        return file_hashes

    def get_previous_hashes_for_repo(repo_id, target_rev):
        cursor.execute("SELECT id FROM commits WHERE repo_id = %s AND revision_number <= %s ORDER BY revision_number ASC", (repo_id, target_rev))
        commits = cursor.fetchall()
        file_hashes = {}
        for c in commits:
            hashes = get_commit_hashes(c['id'])
            file_hashes.update(hashes)
        return file_hashes

    # 4. Setup Initial Base State (Revision 1)
    print_header("SIMULATING WORKSPACE & REPOSITORY SETUP")
    
    file_name = "demo_file.txt"
    local_file_path = os.path.join(demo_base_path, file_name)

    base_content = "Line 1: Hello World\nLine 2: This is common base content.\nLine 3: Hello SVN.\n"
    with open(local_file_path, 'w', encoding='utf-8') as f:
        f.write(base_content)
    base_hash = get_hash(base_content)

    # Store base file encrypted in server objects
    encrypted_base = encrypt_data(base_content.encode('utf-8'))
    os.makedirs(os.path.join(demo_storage_path, 'objects'), exist_ok=True)
    with open(os.path.join(demo_storage_path, 'objects', base_hash), 'wb') as f:
        f.write(encrypted_base)

    # Commit Revision 1
    cursor.execute("DELETE FROM commits WHERE repo_id = %s", (repo_id,)) # Clean up previous demo runs
    cursor.execute(
        "INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
        (repo_id, 1, "Initial base file", get_hash("rev1"), user_id)
    )
    if hasattr(db, 'commit'): db.commit()
    commit_1_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_1_id, file_name, None, base_hash, 'Added', file_name)
    )
    if hasattr(db, 'commit'): db.commit()
    print(f"1. Committed {BOLD}Revision 1{RESET} (Base File) on the server.")

    # Write local metadata to initialize working copy at Revision 1
    write_working_metadata(demo_base_path, repo_id, 1)
    print(f"2. Local working copy initialized at {BOLD}Revision 1{RESET} in metadata.")

    # 5. Simulate Server Changes (Revision 2)
    # A collaborator makes a change at the top of the file and commits
    server_content = "SERVER EDITED THIS LINE\nLine 2: This is common base content.\nLine 3: Hello SVN.\n"
    server_hash = get_hash(server_content)
    encrypted_server = encrypt_data(server_content.encode('utf-8'))
    with open(os.path.join(demo_storage_path, 'objects', server_hash), 'wb') as f:
        f.write(encrypted_server)

    cursor.execute(
        "INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
        (repo_id, 2, "Collaborator modified the top line", get_hash("rev2"), user_id)
    )
    if hasattr(db, 'commit'): db.commit()
    commit_2_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_2_id, file_name, base_hash, server_hash, 'Modified', file_name)
    )
    if hasattr(db, 'commit'): db.commit()
    print(f"3. Committed {BOLD}Revision 2{RESET} (Collaborator edit on Line 1) on the server.")

    # 6. Simulate Local Changes in Workspace
    # You edit the bottom of the file in the workspace WITHOUT committing
    local_content = "Line 1: Hello World\nLine 2: This is common base content.\nI EDITED THIS LOCALLY!\n"
    with open(local_file_path, 'w', encoding='utf-8') as f:
        f.write(local_content)
    print(f"4. You edited {BOLD}Line 3{RESET} locally in your working copy.")

    # We now have:
    # - Base File (Revision 1): Edited neither locally nor remotely.
    # - Server File (Revision 2): Line 1 changed.
    # - Local Workspace File: Line 3 changed.
    # Because the edits are on different lines, SVN pull should automatically merge them!

    # ------------------ START SVN PULL PROCESS ------------------
    print_header("EXECUTING SVN PULL OPERATION")

    # Step 1: Download latest repository changes
    print_step("1", "Download latest repository changes")
    print("-> Reading working copy metadata...")
    meta = read_working_metadata(demo_base_path)
    working_rev = meta['working_revision']
    print(f"   Local Working Copy is at Revision: {BOLD}{working_rev}{RESET}")

    print("-> Fetching latest commit details from server...")
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
    latest_commit = cursor.fetchone()
    latest_rev = latest_commit['revision_number']
    print(f"   Latest Server Revision is: {BOLD}{latest_rev}{RESET}")

    if working_rev < latest_rev:
        print(f"   {GREEN}Changes detected!{RESET} Server has revisions {working_rev+1} to {latest_rev} that are missing locally.")
        print("-> Downloading changes (revisions and file hashes) from repository database...")
        
        # Load file hashes for base commit (Rev 1) and latest commit (Rev 2)
        cursor.execute("SELECT id FROM commits WHERE repo_id = %s AND revision_number = %s", (repo_id, working_rev))
        base_commit = cursor.fetchone()
        base_hashes = get_previous_hashes_for_repo(repo_id, working_rev)
        latest_hashes = get_commit_hashes(latest_commit['id'])
        current_hashes = scan_directory(demo_base_path)
        
        print(f"   Base revision file hash:  {BOLD}{base_hashes.get(file_name)[:12]}{RESET}...")
        print(f"   Latest server file hash: {BOLD}{latest_hashes.get(file_name)[:12]}{RESET}...")
        print(f"   Local workspace file hash:  {BOLD}{current_hashes.get(file_name)[:12]}{RESET}...")
    else:
        print("   Already up-to-date!")
        return

    # Step 3: Merge non-conflicting changes (3-Way Merge)
    print_step("3", "Merge non-conflicting changes (3-way Merge)")
    # We do step 3 before step 2 because we need to calculate which files need a 3-way merge.
    print("-> Detecting conflicts and modifications...")
    conflicts, overwrites = detect_update_conflicts(current_hashes, base_hashes, latest_hashes)
    print(f"   Files modified on both sides (potential conflict): {conflicts}")
    print(f"   Files modified only on server (safe to update):     {overwrites}")

    merged_files = []
    
    for file in conflicts:
        print(f"-> Running 3-way merge algorithm for file: '{file}'")
        dst = os.path.normpath(os.path.join(demo_base_path, file))
        
        # Read the three revisions of the file content
        local_txt = read_file_content(dst)
        
        base_h = base_hashes.get(file)
        base_txt = read_server_file_content(os.path.normpath(os.path.join(demo_storage_path, 'objects', base_h))) if base_h else ""
            
        latest_h = latest_hashes.get(file)
        server_txt = read_server_file_content(os.path.normpath(os.path.join(demo_storage_path, 'objects', latest_h))) if latest_h else ""
        
        print("\n--- BASE TEXT (Revision 1) ---")
        print(base_txt)
        print("--- LOCAL TEXT (Your Workspace) ---")
        print(local_txt)
        print("--- SERVER TEXT (Revision 2) ---")
        print(server_txt)

        # Run 3-way merge
        merged_txt, has_conflict = merge3(base_txt, local_txt, server_txt)
        
        if not has_conflict:
            print(f"   {GREEN}{BOLD}Success!{RESET} 3-way merge was clean (non-conflicting edits). Writing merged text to local folder.")
            with open(dst, 'w', encoding='utf-8') as f:
                f.write(merged_txt)
            merged_files.append(file)
            
            print("\n--- AUTO-MERGED RESULT (demo_file.txt) ---")
            print(merged_txt)
        else:
            print(f"   {RED}{BOLD}Conflict!{RESET} Overlapping changes detected. Writing SVN conflict markers.")
            with open(dst, 'w', encoding='utf-8') as f:
                f.write(merged_txt)
            print(merged_txt)

    # Step 2: Update your local working folder
    print_step("2", "Update your local working folder")
    print("-> Applying clean (non-conflicting) updates and deletions...")
    
    updated_count = 0
    # Copy files that were modified only on the server
    for file, latest_hash in latest_hashes.items():
        dst = os.path.normpath(os.path.join(demo_base_path, file))
        if file not in conflicts:
            if latest_hash != base_hashes.get(file):
                print(f"   Updating {file} from server address {latest_hash[:12]}...")
                src = os.path.join(demo_storage_path, 'objects', latest_hash)
                restore_file_from_objects(src, dst)
                updated_count += 1
                
    # Delete files that were deleted on the server
    for file in base_hashes:
        if file not in latest_hashes:
            dst = os.path.normpath(os.path.join(demo_base_path, file))
            if file not in conflicts:
                if os.path.exists(dst):
                    print(f"   Removing deleted file {file}...")
                    os.remove(dst)
                    
    print(f"   Updated {updated_count} files successfully.")

    # Step 4: Sync your project with server
    print_step("4", "Sync your project with server")
    print("-> Writing synchronization metadata revision...")
    write_working_metadata(demo_base_path, repo_id, latest_rev)
    print(f"   Updated local {BOLD}.svn_metadata.json{RESET} working_revision -> {BOLD}{latest_rev}{RESET}")

    print_header("SVN PULL DEMO COMPLETED SUCCESSFULLY!")
    print(f"{GREEN}The file '{file_name}' now contains both the collaborator's server changes and your local changes merged together!{RESET}")
    print("Please view the file at: d:\\v_labs _imporatant_file\\svn\\test_project\\demo_file.txt")

if __name__ == '__main__':
    main()
