from app import app, pull
from flask import session
import pymysql

with app.app_context():
    db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
    cursor = db.cursor()
    cursor.execute("SELECT id FROM repositories ORDER BY id DESC LIMIT 1")
    repo = cursor.fetchone()
    if repo:
        repo_id = repo['id']
        with app.test_request_context('/pull', json={'repo_id': repo_id}):
            session['user_id'] = 1
            res = pull()
            print(res.get_json())
    else:
        print("No repo found")
