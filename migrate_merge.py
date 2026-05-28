import sys
import os

try:
    import MySQLdb
except ImportError:
    import pymysql
    pymysql.install_as_MySQLdb()
    import MySQLdb

def run_migration():
    conn = MySQLdb.connect(
        host="localhost",
        user="root",
        password="Janish@123",
        db="svn_desktop"
    )
    cursor = conn.cursor()
    
    # Check if column already exists
    cursor.execute("SHOW COLUMNS FROM commits LIKE 'merged_from_commit_id'")
    result = cursor.fetchone()
    
    if not result:
        print("Adding merged_from_commit_id to commits table...")
        cursor.execute("ALTER TABLE commits ADD COLUMN merged_from_commit_id INT DEFAULT NULL")
        conn.commit()
        print("Migration successful.")
    else:
        print("Column merged_from_commit_id already exists.")
        
    cursor.close()
    conn.close()

if __name__ == '__main__':
    run_migration()
