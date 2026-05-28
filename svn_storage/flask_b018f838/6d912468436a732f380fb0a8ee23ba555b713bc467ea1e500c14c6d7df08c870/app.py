import os
import uuid
import hashlib
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import pymysql
from flask import g
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import shutil

from config import Config
from svn_core import (scan_directory, detect_changes, get_file_hash, 
                      create_revision_snapshot, read_file_content, generate_text_diff,
                      read_working_metadata, write_working_metadata, detect_update_conflicts)

class MySQL:
    def __init__(self, app=None):
        self.app = app
        if app is not None:
            self.init_app(app)
            
    def init_app(self, app):
        self.app = app

    @property
    def connection(self):
        if 'mysql_db' not in g:
            cursor_class = pymysql.cursors.Cursor
            if self.app.config.get('MYSQL_CURSORCLASS') == 'DictCursor':
                cursor_class = pymysql.cursors.DictCursor
            g.mysql_db = pymysql.connect(
                host=self.app.config.get('MYSQL_HOST', 'localhost'),
                user=self.app.config.get('MYSQL_USER'),
                password=self.app.config.get('MYSQL_PASSWORD'),
                database=self.app.config.get('MYSQL_DB'),
                cursorclass=cursor_class,
                autocommit=True
            )
        return g.mysql_db

app = Flask(__name__)
app.config.from_object(Config)

mysql = MySQL(app)

@app.teardown_appcontext
def teardown_db(exception):
    db = g.pop('mysql_db', None)
    if db is not None:
        db.close()

# --- Helper Functions ---
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def get_latest_commit(repo_id):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
    return cursor.fetchone()

def get_previous_hashes(commit_id):
    if not commit_id:
        return {}
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT file_name, new_hash FROM revisions WHERE commit_id = %s AND change_type != 'deleted'", (commit_id,))
    rows = cursor.fetchall()
    return {row['file_name']: row['new_hash'] for row in rows}

# --- UI Routes ---
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            # For testing convenience, if user doesn't exist, create one
            if not user:
                hashed_pw = generate_password_hash(password)
                cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", (username, hashed_pw))
                mysql.connection.commit()
                cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
                new_user = cursor.fetchone()
                session['user_id'] = new_user['id']
                session['username'] = new_user['username']
                return redirect(url_for('dashboard'))
            return render_template('login.html', error="Invalid credentials")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE created_by = %s ORDER BY created_at DESC", (session['user_id'],))
    repos = cursor.fetchall()
    return render_template('dashboard.html', repos=repos)

@app.route('/repository/<int:repo_id>')
@login_required
def repository(repo_id):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s AND created_by = %s", (repo_id, session['user_id']))
    repo = cursor.fetchone()
    if not repo:
        return "Repository not found", 404
        
    # Check/write local working copy metadata
    working_dir = repo['repo_path']
    meta = read_working_metadata(working_dir)
    if not meta:
        cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
        latest = cursor.fetchone()
        rev = latest['revision_number'] if latest else 0
        write_working_metadata(working_dir, repo_id, rev)
        meta = {"working_revision": rev}
        
    working_revision = meta.get('working_revision', 0)
        
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC", (repo_id,))
    commits = cursor.fetchall()
    
    return render_template('repository.html', repo=repo, commits=commits, working_revision=working_revision)

# --- API Endpoints ---
@app.route('/create_repository', methods=['POST'])
@login_required
def create_repository():
    repo_name = request.form.get('repo_name')
    repo_path = request.form.get('repo_path')
    
    if not repo_name or not repo_path:
        return jsonify({"success": False, "message": "Missing name or path"})
        
    if not os.path.exists(repo_path):
        return jsonify({"success": False, "message": "Local folder path does not exist!"})
        
    storage_path = os.path.join(app.config['SVN_STORAGE_ROOT'], repo_name.replace(" ", "_") + "_" + str(uuid.uuid4())[:8])
    os.makedirs(storage_path, exist_ok=True)
    
    cursor = mysql.connection.cursor()
    cursor.execute("INSERT INTO repositories (repo_name, repo_path, storage_path, created_by) VALUES (%s, %s, %s, %s)",
                   (repo_name, repo_path, storage_path, session['user_id']))
    repo_id = cursor.lastrowid
    mysql.connection.commit()
    
    # Initialize initial commit
    commit_hash = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                   (repo_id, 0, "Initial Repository Creation", commit_hash, session['user_id']))
    mysql.connection.commit()
    
    return jsonify({"success": True, "repo_id": repo_id})

@app.route('/scan_changes', methods=['GET'])
@login_required
def get_scan_changes():
    repo_id = request.args.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    working_dir = repo['repo_path']
    current_hashes = scan_directory(working_dir)
    
    latest_commit = get_latest_commit(repo_id)
    previous_hashes = get_previous_hashes(latest_commit['id'] if latest_commit else None)
    
    added, modified, deleted = detect_changes(current_hashes, previous_hashes)
    
    changes = []
    for f in added: changes.append({"file": f, "status": "Added", "color": "green"})
    for f in modified: changes.append({"file": f, "status": "Modified", "color": "orange"})
    for f in deleted: changes.append({"file": f, "status": "Deleted", "color": "red"})
    
    return jsonify({"success": True, "changes": changes})

@app.route('/push', methods=['POST'])
@login_required
def push():
    data = request.json
    repo_id = data.get('repo_id')
    commit_message = data.get('commit_message')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    # 1. SVN Out of date check
    meta = read_working_metadata(working_dir)
    if not meta:
        meta = {"working_revision": 0}
        
    latest_commit = get_latest_commit(repo_id)
    if latest_commit and meta['working_revision'] < latest_commit['revision_number']:
        return jsonify({
            "success": False, 
            "message": f"Out of Date: Your working copy is at Revision {meta['working_revision']}, but the repository is at Revision {latest_commit['revision_number']}. Please pull/update changes first!"
        })
        
    current_hashes = scan_directory(working_dir)
    previous_hashes = get_previous_hashes(latest_commit['id'] if latest_commit else None)
    
    added, modified, deleted = detect_changes(current_hashes, previous_hashes)
    
    if not added and not modified and not deleted:
        return jsonify({"success": False, "message": "No changes to push."})
        
    new_rev_number = (latest_commit['revision_number'] + 1) if latest_commit else 1
    commit_hash = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
    
    # Create Snapshot
    all_current_files = list(current_hashes.keys())
    revision_folder = create_revision_snapshot(working_dir, storage_dir, commit_hash, all_current_files)
    
    # Save Commit
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by) VALUES (%s, %s, %s, %s, %s)",
                   (repo_id, new_rev_number, commit_message, commit_hash, session['user_id']))
    commit_id = cursor.lastrowid
    
    # Process Revisions and Diffs
    changes_to_process = []
    for f in added: changes_to_process.append((f, 'added'))
    for f in modified: changes_to_process.append((f, 'modified'))
    for f in deleted: changes_to_process.append((f, 'deleted'))
    
    old_folder = os.path.join(storage_dir, latest_commit['commit_hash']) if latest_commit else None
    
    for file, change_type in changes_to_process:
        new_h = current_hashes.get(file, None)
        old_h = previous_hashes.get(file, None)
        
        cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                       (commit_id, file, old_h, new_h, change_type, revision_folder))
        rev_id = cursor.lastrowid
        
        # Generate diff for added and modified
        old_content = ""
        new_content = ""
        diff_html = ""
        
        if change_type == 'modified' and old_folder:
            old_content = read_file_content(os.path.join(old_folder, file))
            new_content = read_file_content(os.path.join(revision_folder, file))
            diff_html = generate_text_diff(old_content, new_content)
        elif change_type == 'added':
            new_content = read_file_content(os.path.join(revision_folder, file))
            diff_html = generate_text_diff("", new_content)
        elif change_type == 'deleted' and old_folder:
            old_content = read_file_content(os.path.join(old_folder, file))
            diff_html = generate_text_diff(old_content, "")
            
        cursor.execute("INSERT INTO file_changes (revision_id, old_content, new_content, diff_output) VALUES (%s, %s, %s, %s)",
                       (rev_id, old_content, new_content, diff_html))
                       
    mysql.connection.commit()
    
    # Update local working metadata
    write_working_metadata(working_dir, repo_id, new_rev_number)
    
    return jsonify({"success": True, "message": "Push successful."})

@app.route('/pull', methods=['POST'])
@login_required
def pull():
    repo_id = request.json.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    
    latest_commit = get_latest_commit(repo_id)
    if not latest_commit:
        return jsonify({"success": False, "message": "No commits to pull."})
        
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    # Get working copy revision
    meta = read_working_metadata(working_dir)
    if not meta:
        meta = {"working_revision": 0}
        
    working_rev = meta['working_revision']
    
    # Check if already up-to-date
    if working_rev >= latest_commit['revision_number']:
        return jsonify({"success": True, "message": "Already up-to-date."})
        
    # Get base revision commit details
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND revision_number = %s", (repo_id, working_rev))
    base_commit = cursor.fetchone()
    
    # Scan hashes
    base_hashes = scan_directory(os.path.join(storage_dir, base_commit['commit_hash'])) if base_commit else {}
    latest_hashes = scan_directory(os.path.join(storage_dir, latest_commit['commit_hash']))
    current_hashes = scan_directory(working_dir)
    
    # Detect Conflicts
    conflicts, overwrites = detect_update_conflicts(current_hashes, base_hashes, latest_hashes)
    
    if conflicts:
        return jsonify({
            "success": False, 
            "message": f"Conflict detected in files: {', '.join(conflicts)}. Please resolve them or discard local modifications before updating."
        })
        
    # Apply updates
    storage_folder = os.path.join(storage_dir, latest_commit['commit_hash'])
    
    # 1. Copy new/modified files
    for file, latest_hash in latest_hashes.items():
        if current_hashes.get(file) != latest_hash:
            src = os.path.join(storage_folder, file)
            dst = os.path.join(working_dir, file)
            if os.path.exists(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                
    # 2. Delete deleted files
    for file in base_hashes:
        if file not in latest_hashes:
            dst = os.path.join(working_dir, file)
            if os.path.exists(dst):
                try:
                    os.remove(dst)
                except Exception:
                    pass
                    
    # Update working copy metadata
    write_working_metadata(working_dir, repo_id, latest_commit['revision_number'])
    
    return jsonify({
        "success": True, 
        "message": f"Pull completed. Updated to Revision {latest_commit['revision_number']}."
    })

@app.route('/restore_revision', methods=['POST'])
@login_required
def restore_revision():
    data = request.json
    repo_id = data.get('repo_id')
    revision_number = data.get('revision_number')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND revision_number = %s", (repo_id, revision_number))
    commit = cursor.fetchone()
    
    if not commit:
        return jsonify({"success": False, "message": "Revision not found."})
        
    storage_folder = os.path.join(repo['storage_path'], commit['commit_hash'])
    working_dir = repo['repo_path']
    
    # Clear working directory except ignored files (basic implementation)
    for f in os.listdir(working_dir):
        if f not in {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build'}:
            full_path = os.path.join(working_dir, f)
            if os.path.isfile(full_path):
                os.remove(full_path)
            elif os.path.isdir(full_path):
                shutil.rmtree(full_path)
                
    # Copy from snapshot
    for root, dirs, files in os.walk(storage_folder):
        for file in files:
            src = os.path.join(root, file)
            rel_path = os.path.relpath(src, storage_folder)
            dst = os.path.join(working_dir, rel_path)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            
    # Log restore
    cursor.execute("INSERT INTO restore_logs (repo_id, restored_revision, restored_by) VALUES (%s, %s, %s)",
                   (repo_id, revision_number, session['user_id']))
    mysql.connection.commit()
    
    # Update working copy metadata
    write_working_metadata(working_dir, repo_id, revision_number)
    
    return jsonify({"success": True, "message": f"Restored to Revision {revision_number}."})

@app.route('/history/<int:repo_id>')
@login_required
def get_history(repo_id):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC", (repo_id,))
    commits = cursor.fetchall()
    return jsonify({"success": True, "commits": commits})

@app.route('/compare/<int:commit_id>')
@login_required
def compare_revision(commit_id):
    cursor = mysql.connection.cursor()
    cursor.execute('''
        SELECT r.file_name, r.change_type, fc.diff_output 
        FROM revisions r 
        JOIN file_changes fc ON r.id = fc.revision_id 
        WHERE r.commit_id = %s
    ''', (commit_id,))
    changes = cursor.fetchall()
    
    return jsonify({"success": True, "changes": changes})

@app.route('/repository_status')
@login_required
def repository_status():
    repo_id = request.args.get('repo_id')
    latest_commit = get_latest_commit(repo_id)
    return jsonify({"success": True, "latest_revision": latest_commit['revision_number'] if latest_commit else 0})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
