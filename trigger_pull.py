import requests
import json
import time

s = requests.Session()
res = s.post('http://127.0.0.1:5001/login', data={'username': 'testuser', 'password': 'testpassword'})
if res.status_code != 200:
    print("Login failed")

# get repo_id
import pymysql
db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop", cursorclass=pymysql.cursors.DictCursor)
cursor = db.cursor()
cursor.execute("SELECT id FROM repositories ORDER BY id DESC LIMIT 1")
repo_id = cursor.fetchone()['id']

# Trigger pull
pull_res = s.post('http://127.0.0.1:5001/pull', json={'repo_id': repo_id})
print("Pull Response:", pull_res.json())
