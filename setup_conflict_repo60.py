import os
import datetime
import hashlib
import pymysql
from svn_core import encrypt_data, write_working_metadata, get_file_hash

def get_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
cursor = db.cursor()

repo_id = 60
cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
repo = cursor.fetchone()

working_dir = repo['repo_path']
storage_dir = repo['storage_path']
user_id = repo['created_by']

# Server content (Revision 2)
server_content = "This is the server's conflicting change for system_idle_new.txt.\nIt has been modified by another developer."
server_hash = get_hash(server_content)
encrypted_server = encrypt_data(server_content.encode('utf-8'))
os.makedirs(os.path.join(storage_dir, 'objects'), exist_ok=True)
with open(os.path.join(storage_dir, 'objects', server_hash), 'wb') as f:
    f.write(encrypted_server)

# Get previous hash
cursor.execute("SELECT new_hash FROM revisions WHERE commit_id = (SELECT id FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1) AND file_name = 'system_idle_new.txt'", (repo_id,))
old_hash_row = cursor.fetchone()
old_hash = old_hash_row['new_hash'] if old_hash_row else None

# Commit 2
commit_hash_2 = get_hash(f"commit_2_{datetime.datetime.now()}")
cursor.execute(
    "INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
    (repo_id, 2, "Server update (Incoming Change)", commit_hash_2, user_id)
)
db.commit()
commit_2_id = cursor.lastrowid

cursor.execute(
    "INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
    (commit_2_id, 'system_idle_new.txt', old_hash, server_hash, 'Modified', 'system_idle_new.txt')
)
db.commit()

# Local content
local_content = "This is your local unpushed change for system_idle_new.txt.\nYou are trying to keep this text."
with open(os.path.join(working_dir, 'system_idle_new.txt'), 'w', encoding='utf-8') as f:
    f.write(local_content)

write_working_metadata(working_dir, repo_id, 1)

print("Conflict setup successfully for repo 60.")
