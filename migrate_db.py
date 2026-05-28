import pymysql

def migrate():
    db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop")
    cursor = db.cursor()
    
    print("Creating branches table...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS branches (
            id INT AUTO_INCREMENT PRIMARY KEY,
            repo_id INT NOT NULL,
            branch_name VARCHAR(100) NOT NULL,
            head_revision INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY (repo_id, branch_name),
            FOREIGN KEY (repo_id) REFERENCES repositories(id) ON DELETE CASCADE
        )
    """)
    
    print("Checking if branch_name exists in commits table...")
    cursor.execute("SHOW COLUMNS FROM commits LIKE 'branch_name'")
    if not cursor.fetchone():
        print("Adding branch_name to commits table...")
        cursor.execute("ALTER TABLE commits ADD COLUMN branch_name VARCHAR(100) DEFAULT 'main'")
    
    # Ensure every repository has a 'main' branch
    cursor.execute("SELECT id FROM repositories")
    repos = cursor.fetchall()
    for (repo_id,) in repos:
        cursor.execute("SELECT id FROM branches WHERE repo_id = %s AND branch_name = 'main'", (repo_id,))
        if not cursor.fetchone():
            print(f"Creating main branch for repo {repo_id}")
            # Find the latest revision for this repo to set as head_revision
            cursor.execute("SELECT revision_number FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
            latest_commit = cursor.fetchone()
            head_rev = latest_commit[0] if latest_commit else 0
            
            cursor.execute("INSERT INTO branches (repo_id, branch_name, head_revision) VALUES (%s, 'main', %s)", (repo_id, head_rev))
            
    # Set all existing commits to branch_name = 'main'
    cursor.execute("UPDATE commits SET branch_name = 'main' WHERE branch_name IS NULL")
    
    db.commit()
    print("Migration complete!")

if __name__ == '__main__':
    migrate()
