import requests
import os

BASE_URL = 'http://127.0.0.1:5001'
session = requests.Session()

def test_flow():
    # 1. Login (Should register if not exists)
    print("Testing Login...")
    session.post(f"{BASE_URL}/signup", data={
        "username": "test_user",
        "password": "test_password",
        "confirm_password": "test_password"
    })
    
    res = session.post(f"{BASE_URL}/login", data={
        "username": "test_user",
        "password": "test_password"
    })
    if res.status_code == 200 and "Dashboard" in res.text:
        print("[OK] Login successful!")
    else:
        print("[FAIL] Login failed.")
        return

    # Clean up test_project directory
    import shutil
    project_dir = r"d:\v_labs _imporatant_file\svn\test_project"
    if os.path.exists(project_dir):
        shutil.rmtree(project_dir)
    os.makedirs(project_dir, exist_ok=True)

    # 2. Create Repository
    print("Testing Create Repository...")
    res = session.post(f"{BASE_URL}/create_repository", data={
        "repo_name": "TestRepo",
        "repo_path": r"d:\v_labs _imporatant_file\svn\test_project"
    })
    
    repo_data = res.json()
    if repo_data.get('success'):
        repo_id = repo_data['repo_id']
        print(f"[OK] Repository created with ID: {repo_id}")
    else:
        print(f"[FAIL] Repository creation failed: {repo_data.get('message')}")
        return

    # Create a dummy file in the project directory
    dummy_file = r"d:\v_labs _imporatant_file\svn\test_project\test_file.txt"
    with open(dummy_file, 'w') as f:
        f.write("Hello SVN Revision 1\nLine 2\n")
    print(f"Created dummy file: {dummy_file}")

    # 3. Scan Changes
    print("Testing Scan Changes...")
    res = session.get(f"{BASE_URL}/scan_changes", params={"repo_id": repo_id})
    scan_data = res.json()
    if scan_data.get('success'):
        print(f"[OK] Scan changes succeeded: {scan_data.get('changes')}")
    else:
        print(f"[FAIL] Scan changes failed.")
        return

    # 4. Push Changes
    print("Testing Push changes...")
    res = session.post(f"{BASE_URL}/push", json={
        "repo_id": repo_id,
        "commit_message": "Add test_file.txt with initial content"
    })
    push_data = res.json()
    if push_data.get('success'):
        print(f"[OK] Push succeeded: {push_data.get('message')}")
    else:
        print(f"[FAIL] Push failed: {push_data.get('message')}")
        return

    # Modify the dummy file
    with open(dummy_file, 'a') as f:
        f.write("Line 3 (Modified)\n")
    print("Modified dummy file.")

    # 5. Push modified changes
    print("Testing Push modifications...")
    res = session.post(f"{BASE_URL}/push", json={
        "repo_id": repo_id,
        "commit_message": "Modify test_file.txt with line 3"
    })
    push_data = res.json()
    if push_data.get('success'):
        print(f"[OK] Push modifications succeeded: {push_data.get('message')}")
    else:
        print(f"[FAIL] Push modifications failed: {push_data.get('message')}")
        return

    # --- SVN Out-of-date and Conflict Checks ---
    print("\n--- Testing SVN Centralized Version Control Logic ---")
    
    # 5.1 Simulate out-of-date working copy by writing working_revision = 1 manually
    metadata_file = r"d:\v_labs _imporatant_file\svn\test_project\.svn_metadata.json"
    import json
    with open(metadata_file, 'r') as f:
        meta_content = json.load(f)
    meta_content['working_revision'] = 1
    with open(metadata_file, 'w') as f:
        json.dump(meta_content, f, indent=4)
    print("Manually rolled back local metadata to Revision 1.")
    
    # Make a local edit
    with open(dummy_file, 'w') as f:
        f.write("Hello SVN Revision 1\nLine 2\nLine 3 (Conflict local edit)\n")
        
    # Attempt pushing while out-of-date
    print("Testing push rejection due to out-of-date working copy...")
    res = session.post(f"{BASE_URL}/push", json={
        "repo_id": repo_id,
        "commit_message": "Push which should fail"
    })
    push_out_of_date = res.json()
    msg = push_out_of_date.get('message', '').lower()
    if not push_out_of_date.get('success') and ("out of date" in msg or "conflict" in msg):
        print(f"[OK] Out-of-date push correctly rejected: {push_out_of_date.get('message')}")
    else:
        print(f"[FAIL] Out-of-date push was not rejected as expected: {push_out_of_date}")
        return

    # Attempt updating (pulling) while having a conflict
    print("Testing pull conflict detection...")
    res = session.post(f"{BASE_URL}/pull", json={"repo_id": repo_id})
    try:
        pull_conflict = res.json()
    except Exception as e:
        print("PULL ERROR RESPONSE TEXT:", res.text)
        raise e
    has_conflict_status = any(f.get('status') == 'C' for f in pull_conflict.get('affected_files', []))
    if pull_conflict.get('success') and has_conflict_status:
        print(f"[OK] Conflict correctly detected and handled via inline markers!")
    else:
        print(f"[FAIL] Conflict not handled as expected: {pull_conflict}")
        return

    # Verify SVN conflict files were generated in working directory
    with open(dummy_file, 'r', encoding='utf-8') as f:
        content = f.read()
    if "<<<<<<< mine as my code" in content and ">>>>>>> their as server code" in content:
        print("[OK] Exact 'mine as my code' and 'their as server code' markers correctly generated in filesystem!")
    else:
        print(f"[FAIL] Conflict markers not found! File content:\n{content}")
        return

    
    # --- Testing Branching Logic ---
    print("\n--- Testing Branching Logic ---")
    print("Creating 'dev' branch...")
    res = session.post(f"{BASE_URL}/create_branch", json={"repo_id": repo_id, "branch_name": "dev"})
    print(res.json())
    
    print("Switching to 'dev' branch...")
    res = session.post(f"{BASE_URL}/switch_branch", json={"repo_id": repo_id, "branch_name": "dev"})
    print(res.json())
    
    print("Modifying file on 'dev' branch...")
    with open(dummy_file, 'a') as f:
        f.write("\nThis line is only on the dev branch.")
        
    print("Pushing 'dev' branch...")
    session.post(f"{BASE_URL}/push", json={"repo_id": repo_id, "commit_message": "Dev branch commit"})
    
    print("Switching back to 'main' branch...")
    session.post(f"{BASE_URL}/switch_branch", json={"repo_id": repo_id, "branch_name": "main"})
    
    with open(dummy_file, 'r') as f:
        content = f.read()
    if "only on the dev branch" in content:
        print("[FAIL] 'main' branch contains 'dev' changes!")
    else:
        print("[OK] 'main' branch successfully checked out without 'dev' changes.")
        
    print("Switching back to 'dev' branch...")
    session.post(f"{BASE_URL}/switch_branch", json={"repo_id": repo_id, "branch_name": "dev"})
    with open(dummy_file, 'r') as f:
        content = f.read()
    if "only on the dev branch" in content:
        print("[OK] 'dev' branch successfully checked out with 'dev' changes.")
    else:
        print("[FAIL] 'dev' branch missing its changes!")
        
    print("\n--- Testing Cross-Branch Merging ---")
    print("Modifying file on 'main' branch...")
    session.post(f"{BASE_URL}/switch_branch", json={"repo_id": repo_id, "branch_name": "main"})
    with open(dummy_file, 'a') as f:
        f.write("\nThis line was added on main later.")
    session.post(f"{BASE_URL}/push", json={"repo_id": repo_id, "commit_message": "Main branch commit later"})
    
    print("Switching to 'dev' and pulling from 'main' (Merge)...")
    session.post(f"{BASE_URL}/switch_branch", json={"repo_id": repo_id, "branch_name": "dev"})
    
    res = session.post(f"{BASE_URL}/pull", json={"repo_id": repo_id, "branch_name": "main"})
    print("Pull response:", res.json().get('message', ''))
    
    with open(dummy_file, 'r') as f:
        content = f.read()
    if "added on main later" in content and "only on the dev branch" in content:
        print("[OK] Merge successful! Both main and dev changes exist in the working directory.")
    else:
        print("[FAIL] Merge failed! Content:", content)
        
    print("Pushing merged 'dev' directly back to 'main'...")
    # This should push our merged dev directory to main
    res = session.post(f"{BASE_URL}/push", json={"repo_id": repo_id, "commit_message": "Merged dev into main", "branch_name": "main"})
    print("Push response:", res.json().get('message', ''))
    
    print("----------------------------------------------------")

    # Get history to find commit id
    res = session.get(f"{BASE_URL}/history/{repo_id}")
    history_data = res.json()
    if history_data.get('success'):
        commits = history_data.get('commits')
        print(f"Commit history: {[(c['revision_number'], c['commit_message']) for c in commits]}")
        
        # Compare latest commit
        latest_commit_id = commits[0]['id']
        res = session.get(f"{BASE_URL}/compare/{latest_commit_id}")
        compare_data = res.json()
        if compare_data.get('success'):
            print(f"[OK] Compare succeeded. Found diff: {compare_data.get('changes')[0]['change_type']}")
        else:
            print("[FAIL] Compare failed.")
    else:
        print("[FAIL] Getting history failed.")

if __name__ == '__main__':
    test_flow()
