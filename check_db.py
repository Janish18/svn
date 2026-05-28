import pymysql
import json

db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
cursor = db.cursor()
cursor.execute("SELECT * FROM repositories WHERE id = 60")
repo = cursor.fetchone()
print("Repo:", repo)

cursor.execute("SELECT * FROM commits WHERE repo_id = 60 ORDER BY revision_number")
commits = cursor.fetchall()
for c in commits:
    print("Commit:", c['revision_number'], c['commit_message'])

cursor.execute("SELECT * FROM revisions WHERE commit_id IN (SELECT id FROM commits WHERE repo_id = 60)")
revisions = cursor.fetchall()
for r in revisions:
    print("Revision file:", r['file_name'], r['change_type'])
