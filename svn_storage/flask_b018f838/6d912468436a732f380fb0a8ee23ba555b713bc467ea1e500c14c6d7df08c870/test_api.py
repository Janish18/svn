import requests
import os

BASE_URL = 'http://127.0.0.1:5000'
session = requests.Session()

def test_flow():
    # 1. Login (Should register if not exists)
    print("Testing Login...")
    res = session.post(f"{BASE_URL}/login", data={
        "username": "test_user",
        "password": "test_password"
    })
    if res.status_code == 200 and "Dashboard" in res.text:
        print("[OK] Login successful!")
    else:
        print("[FAIL] Login failed.")
        return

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
    if not push_out_of_date.get('success') and "Out of Date" in push_out_of_date.get('message'):
        print(f"[OK] Out-of-date push correctly rejected: {push_out_of_date.get('message')}")
    else:
        print(f"[FAIL] Out-of-date push was not rejected as expected: {push_out_of_date}")
        return

    # Attempt updating (pulling) while having a conflict
    print("Testing pull conflict detection...")
    res = session.post(f"{BASE_URL}/pull", json={"repo_id": repo_id})
    pull_conflict = res.json()
    if not pull_conflict.get('success') and "Conflict detected" in pull_conflict.get('message'):
        print(f"[OK] Conflict correctly detected: {pull_conflict.get('message')}")
    else:
        print(f"[FAIL] Conflict not detected: {pull_conflict}")
        return

    # Resolve conflict (discard local edit by restoring file to revision 1 base)
    print("Resolving conflict (restoring file)...")
    with open(dummy_file, 'w') as f:
        f.write("Hello SVN Revision 1\nLine 2\n") # matches revision 1 base
        
    # Pull again (Update to latest)
    print("Testing pull after conflict resolution...")
    res = session.post(f"{BASE_URL}/pull", json={"repo_id": repo_id})
    pull_success = res.json()
    if pull_success.get('success'):
        print(f"[OK] Pull succeeded after resolution: {pull_success.get('message')}")
    else:
        print(f"[FAIL] Pull failed: {pull_success}")
        return

    # Verify metadata is now updated to latest (Revision 2)
    with open(metadata_file, 'r') as f:
        meta_content = json.load(f)
    print(f"Current local working copy revision is: {meta_content['working_revision']}")
    
    # Make a clean change and push
    with open(dummy_file, 'a') as f:
        f.write("Line 4 (Clean change)\n")
        
    print("Testing push after successful update...")
    res = session.post(f"{BASE_URL}/push", json={
        "repo_id": repo_id,
        "commit_message": "Push clean modification to revision 3"
    })
    push_clean = res.json()
    if push_clean.get('success'):
        print(f"[OK] Clean push succeeded: {push_clean.get('message')}")
    else:
        print(f"[FAIL] Clean push failed: {push_clean}")
        return
        
    print("----------------------------------------------------\n")

    # 6. Compare
    print("Testing Compare...")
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
