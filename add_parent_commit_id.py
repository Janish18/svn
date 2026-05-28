import os
import pymysql

# Update these details according to your setup if needed
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'Janish@123',  # XAMPP default is usually empty password
    'database': 'svn_desktop'
}

def migrate():
    conn = pymysql.connect(**db_config)
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    
    # 1. Add parent_commit_id column
    try:
        cursor.execute("ALTER TABLE commits ADD COLUMN parent_commit_id INT DEFAULT NULL")
        print("Added parent_commit_id column.")
    except Exception as e:
        if "Duplicate column name" in str(e):
            print("Column parent_commit_id already exists.")
        else:
            print("Error adding column:", e)
            
    conn.commit()
    
    # 2. Backfill parent_commit_id for existing commits
    cursor.execute("SELECT id, repo_id, revision_number, branch_name FROM commits ORDER BY repo_id, revision_number ASC")
    all_commits = cursor.fetchall()
    
    for commit in all_commits:
        if commit['revision_number'] > 0:
            # Find the previous commit in the SAME repo and branch
            cursor.execute("""
                SELECT id FROM commits 
                WHERE repo_id = %s AND branch_name = %s AND revision_number < %s 
                ORDER BY revision_number DESC LIMIT 1
            """, (commit['repo_id'], commit['branch_name'], commit['revision_number']))
            parent = cursor.fetchone()
            if parent:
                cursor.execute("UPDATE commits SET parent_commit_id = %s WHERE id = %s", (parent['id'], commit['id']))
                
    conn.commit()
    print("Backfilled parent_commit_id for existing commits.")
    conn.close()

if __name__ == '__main__':
    migrate()
