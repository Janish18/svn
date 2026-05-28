import os
import pymysql

def main():
    print("Connecting to DB...")
    db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    cursor = db.cursor()
    
    print("Finding primary repository (ID 1)...")
    cursor.execute("SELECT * FROM repositories WHERE id = 1")
    repo1 = cursor.fetchone()
    
    if not repo1:
        print("Primary repository not found! Please ensure setup_full_demo.py was run first.")
        return
        
    cursor.execute("SELECT * FROM repositories WHERE repo_name = 'Colleague Workspace'")
    if cursor.fetchone():
        print("Colleague Workspace already exists in database.")
        return
        
    print("Creating Colleague Workspace...")
    target_path = r"d:\v_labs _imporatant_file\svn\test_project_colleague"
    os.makedirs(target_path, exist_ok=True)
    
    cursor.execute("INSERT INTO repositories (repo_name, repo_path, storage_path, created_by, server_repo_id) VALUES (%s, %s, %s, %s, %s)",
                   ("Colleague Workspace", target_path, repo1['storage_path'], repo1['created_by'], 1))
                   
    print(f"\n--- SUCCESS ---")
    print(f"Colleague Workspace has been created at: {target_path}")
    print(f"It is securely linked to the same server repository as {repo1['repo_name']}!")
    print("You can now open it from the dashboard, click PULL, and it will download the server's codebase!")

if __name__ == '__main__':
    main()
