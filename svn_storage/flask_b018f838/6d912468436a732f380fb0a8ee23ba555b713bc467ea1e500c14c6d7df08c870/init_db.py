import sys
try:
    import MySQLdb
except ImportError:
    try:
        import pymysql
        pymysql.install_as_MySQLdb()
        import MySQLdb
    except ImportError:
        print("Please install mysqlclient or pymysql")
        sys.exit(1)

def init_db():
    conn = MySQLdb.connect(
        host="localhost",
        user="root",
        password="Janish@123"
    )
    cursor = conn.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS svn_desktop")
    cursor.execute("USE svn_desktop")
    
    # Create tables
    tables = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS repositories (
            id INT AUTO_INCREMENT PRIMARY KEY,
            repo_name VARCHAR(100) NOT NULL,
            repo_path VARCHAR(255) NOT NULL,
            storage_path VARCHAR(255) NOT NULL,
            created_by INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS commits (
            id INT AUTO_INCREMENT PRIMARY KEY,
            repo_id INT NOT NULL,
            revision_number INT NOT NULL,
            commit_message TEXT NOT NULL,
            commit_hash VARCHAR(64) NOT NULL,
            committed_by INT NOT NULL,
            committed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES repositories(id),
            FOREIGN KEY (committed_by) REFERENCES users(id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS revisions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            commit_id INT NOT NULL,
            file_name VARCHAR(255) NOT NULL,
            old_hash VARCHAR(64),
            new_hash VARCHAR(64),
            change_type VARCHAR(20) NOT NULL,
            revision_path VARCHAR(255) NOT NULL,
            FOREIGN KEY (commit_id) REFERENCES commits(id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS file_changes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            revision_id INT NOT NULL,
            old_content LONGTEXT,
            new_content LONGTEXT,
            diff_output LONGTEXT,
            FOREIGN KEY (revision_id) REFERENCES revisions(id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS restore_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            repo_id INT NOT NULL,
            restored_revision INT NOT NULL,
            restored_by INT NOT NULL,
            restored_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES repositories(id),
            FOREIGN KEY (restored_by) REFERENCES users(id)
        )
        """
    ]
    
    for table in tables:
        cursor.execute(table)
        
    conn.commit()
    cursor.close()
    conn.close()
    print("Database 'svn_desktop' and all tables initialized successfully.")

if __name__ == '__main__':
    init_db()
