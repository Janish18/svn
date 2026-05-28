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
