from app import app, save_resolved_file
from flask import session
import pymysql

with app.app_context():
    db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
    cursor = db.cursor()
    cursor.execute("SELECT id FROM repositories ORDER BY id DESC LIMIT 1")
    repo = cursor.fetchone()
    if repo:
        repo_id = repo['id']
        with app.test_request_context('/save_resolved_file', json={'repo_id': repo_id, 'file': 'test_file.txt', 'content': open('d:\\v_labs _imporatant_file\\svn\\test_project\\test_file.txt').read()}):
            session['user_id'] = 1
            res = save_resolved_file()
            print(res.get_json())
    else:
        print("No repo found")
