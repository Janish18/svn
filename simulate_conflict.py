import sys
from app import app, mysql

with app.test_client() as client:
    with app.app_context():
        # Login
        res = client.post('/login', data={'username': 'testuser', 'password': 'testpassword'})
        
        # Get repo
        import pymysql
        db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
        cursor = db.cursor()
        cursor.execute("SELECT id FROM repositories ORDER BY id DESC LIMIT 1")
        repo_id = cursor.fetchone()['id']
        
        # Pull
        res = client.post('/pull', json={'repo_id': repo_id})
        print(res.get_json())
