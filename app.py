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
                      store_files_in_objects, read_file_content, generate_text_diff,
                      read_working_metadata, write_working_metadata, detect_update_conflicts,
                      read_server_file_content, restore_file_from_objects,
                      encrypt_text, decrypt_text, encrypt_data)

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
            try:
                g.mysql_db = pymysql.connect(
                    host=self.app.config.get('MYSQL_HOST', 'localhost'),
                    user=self.app.config.get('MYSQL_USER'),
                    password=self.app.config.get('MYSQL_PASSWORD'),
                    database=self.app.config.get('MYSQL_DB'),
                    cursorclass=cursor_class,
                    autocommit=True
                )
            except Exception:
                from local_db_emulator import LocalDBConnection
                g.mysql_db = LocalDBConnection()
        return g.mysql_db

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = 'super_secret_key'

@app.after_request
def add_header(r):
    r.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    r.headers["Pragma"] = "no-cache"
    r.headers["Expires"] = "0"
    return r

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

def get_latest_commit(repo_id, branch_name='main'):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND branch_name = %s ORDER BY revision_number DESC LIMIT 1", (repo_id, branch_name))
    return cursor.fetchone()

def get_previous_hashes(commit_id):
    if not commit_id:
        return {}
        
    cursor = mysql.connection.cursor()
    
    # Trace path back to root using parent_commit_id
    commit_chain = []
    current_id = commit_id
    while current_id:
        cursor.execute("SELECT id, parent_commit_id FROM commits WHERE id = %s", (current_id,))
        c_info = cursor.fetchone()
        if not c_info:
            break
        commit_chain.insert(0, c_info['id'])
        current_id = c_info['parent_commit_id']
        
    file_hashes = {}
    for c_id in commit_chain:
        cursor.execute("SELECT file_name, new_hash, change_type FROM revisions WHERE commit_id = %s", (c_id,))
        revs = cursor.fetchall()
        for r in revs:
            if r['change_type'] == 'deleted':
                file_hashes.pop(r['file_name'], None)
            else:
                file_hashes[r['file_name']] = r['new_hash']
    return file_hashes

def get_commit_chain(commit_id):
    if not commit_id:
        return []
    cursor = mysql.connection.cursor()
    visited = []
    queue = [commit_id]
    while queue:
        curr = queue.pop(0)
        if curr in visited:
            continue
        visited.append(curr)
        cursor.execute("SELECT parent_commit_id, merged_from_commit_id FROM commits WHERE id = %s", (curr,))
        c_info = cursor.fetchone()
        if c_info:
            if c_info['parent_commit_id']:
                queue.append(c_info['parent_commit_id'])
            if c_info.get('merged_from_commit_id'):
                queue.append(c_info['merged_from_commit_id'])
    return visited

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
            return render_template('login.html', error="Invalid username or password")
            
    success = request.args.get('success')
    return render_template('login.html', success=success)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not username or not password:
            return render_template('signup.html', error="Username and password are required")
        
        if len(username) < 3:
            return render_template('signup.html', error="Username must be at least 3 characters")
        
        if len(password) < 4:
            return render_template('signup.html', error="Password must be at least 4 characters")
        
        if password != confirm_password:
            return render_template('signup.html', error="Passwords do not match")
        
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            return render_template('signup.html', error="Username already taken. Please choose another.")
        
        hashed_pw = generate_password_hash(password)
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", (username, hashed_pw))
        mysql.connection.commit()
        
        return redirect(url_for('login', success="Account created successfully! Please sign in."))
    
    return render_template('signup.html')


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
    
    cursor.execute("SELECT id, repo_name FROM repositories")
    all_repos = cursor.fetchall()
    
    return render_template('dashboard.html', repos=repos, all_repos=all_repos)

@app.route('/delete_repo', methods=['POST'])
@login_required
def delete_repo():
    """
    Delete a repository permanently.
    Only the repository owner may delete it.
    The DB row is removed and the on-disk storage folder is deleted.
    Returns JSON {success: bool, message: str}
    """
    repo_id = request.json.get('repo_id')
    if not repo_id:
        return jsonify({'success': False, 'message': 'Missing repo_id'}), 400

    # Verify that the repository exists and belongs to the current user
    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT storage_path, created_by FROM repositories WHERE id = %s",
        (repo_id,)
    )
    repo = cursor.fetchone()
    if not repo:
        return jsonify({'success': False, 'message': 'Repository not found'}), 404
    if repo['created_by'] != session['user_id']:
        return jsonify({'success': False, 'message': 'Permission denied'}), 403

    storage_path = repo['storage_path']

    try:
        # 1. Delete dependent rows to avoid foreign key constraints
        cursor.execute("DELETE FROM file_changes WHERE revision_id IN (SELECT id FROM revisions WHERE commit_id IN (SELECT id FROM commits WHERE repo_id = %s))", (repo_id,))
        cursor.execute("DELETE FROM revisions WHERE commit_id IN (SELECT id FROM commits WHERE repo_id = %s)", (repo_id,))
        cursor.execute("DELETE FROM commits WHERE repo_id = %s", (repo_id,))
        cursor.execute("DELETE FROM restore_logs WHERE repo_id = %s", (repo_id,))
        cursor.execute("DELETE FROM branches WHERE repo_id = %s", (repo_id,))

        # 2. Remove the DB entry
        cursor.execute(
            "DELETE FROM repositories WHERE id = %s AND created_by = %s",
            (repo_id, session['user_id'])
        )
        mysql.connection.commit()

        # 2. Remove the on-disk folder (hard delete)
        shutil.rmtree(storage_path, ignore_errors=True)

        return jsonify({'success': True, 'message': 'Repository deleted.'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/commit_changes/<int:repo_id>')
@login_required
def commit_changes(repo_id):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return "Repository not found", 404
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    
    # Get branches
    cursor.execute("SELECT branch_name FROM branches WHERE repo_id = %s", (server_id,))
    branches = [row['branch_name'] for row in cursor.fetchall()]
    
    # Get current branch
    working_dir = repo['repo_path']
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    return render_template('commit_changes.html', repo=repo, branches=branches, current_branch=current_branch)


@app.route('/repository/<int:repo_id>')
@login_required
def repository(repo_id):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return "Repository not found", 404
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    
    # Check/write local working copy metadata
    working_dir = repo['repo_path']
    meta = read_working_metadata(working_dir)
    if not meta:
        cursor.execute("SELECT * FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (server_id,))
        latest = cursor.fetchone()
        rev = latest['revision_number'] if latest else 0
        write_working_metadata(working_dir, repo_id, rev)
        meta = {"working_revision": rev}
        
    working_revision = meta.get('working_revision', 0)
    current_branch = meta.get('current_branch', 'main')
        
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND branch_name = %s ORDER BY revision_number DESC", (server_id, current_branch))
    commits = cursor.fetchall()
    
    cursor.execute("SELECT branch_name FROM branches WHERE repo_id = %s ORDER BY branch_name ASC", (server_id,))
    branches = [b['branch_name'] for b in cursor.fetchall()]
    
    # Scan working directory for active conflict files (.mine suffix)
    has_conflicts = False
    conflict_files = []
    if os.path.exists(working_dir):
        for root, _, files in os.walk(working_dir):
            for f in files:
                if f.endswith('.mine'):
                    rel = os.path.relpath(os.path.join(root, f), working_dir)
                    original_rel = rel[:-5].replace('\\', '/')
                    conflict_files.append(original_rel)
                    has_conflicts = True

    # Fetch latest version for each file
    file_versions = {}
    cursor.execute('''
        SELECT r.file_name, MAX(c.revision_number) as ver 
        FROM revisions r 
        JOIN commits c ON r.commit_id = c.id 
        WHERE c.repo_id = %s AND c.branch_name = %s AND c.revision_number <= %s
        GROUP BY r.file_name
    ''', (server_id, current_branch, working_revision))
    for row in cursor.fetchall():
        file_versions[row['file_name']] = row['ver']

    # Get a list of files in the repository
    repo_files = []
    if os.path.exists(working_dir):
        for root, _, files in os.walk(working_dir):
            # Exclude standard internal folders
            if '.svn_desktop' in root or '__pycache__' in root or '.git' in root:
                continue
            for f in files:
                if f.endswith('.mine'):
                    continue
                rel = os.path.relpath(os.path.join(root, f), working_dir)
                rel_fwd = rel.replace('\\', '/')
                ver = file_versions.get(rel_fwd, "New")
                repo_files.append({"name": rel_fwd, "version": ver})
    
    repo_files.sort(key=lambda x: x["name"])
                    
    return render_template(
        'repository.html', 
        repo=repo, 
        commits=commits, 
        working_revision=working_revision,
        current_branch=current_branch,
        branches=branches,
        has_conflicts=has_conflicts,
        conflict_files=conflict_files,
        repo_files=repo_files
    )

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
        
    storage_root = app.config.get('SVN_STORAGE_ROOT')
    server_present = False
    if storage_root:
        try:
            os.makedirs(storage_root, exist_ok=True)
            server_present = os.path.exists(storage_root)
        except Exception:
            server_present = False
            
    if server_present:
        storage_path = os.path.normpath(os.path.join(storage_root, repo_name.replace(" ", "_") + "_" + str(uuid.uuid4())[:8]))
    else:
        storage_path = os.path.normpath(os.path.join(repo_path, '.svn_storage'))
        
    os.makedirs(storage_path, exist_ok=True)
    
    current_hashes = scan_directory(repo_path)
    commit_hash = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
    
    cursor = mysql.connection.cursor()
    cursor.execute("INSERT INTO repositories (repo_name, repo_path, storage_path, created_by) VALUES (%s, %s, %s, %s)",
                   (repo_name, repo_path, storage_path, session['user_id']))
    repo_id = cursor.lastrowid
    
    # Initialize initial commit (Revision 0)
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by, branch_name, parent_commit_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                   (repo_id, 0, "Initial Repository Creation", commit_hash, session['user_id'], 'main', None))
    commit_id = cursor.lastrowid
    
    # Initialize main branch
    cursor.execute("INSERT INTO branches (repo_id, branch_name, head_revision) VALUES (%s, %s, %s)",
                   (repo_id, 'main', 0))
    
    # If there are existing files in the local directory, store them to the server immediately
    if current_hashes:
        all_files = list(current_hashes.keys())
        objects_dir = store_files_in_objects(repo_path, storage_path, all_files)
        
        for file in all_files:
            new_h = current_hashes[file]
            revision_path = os.path.normpath(os.path.join(objects_dir, new_h))
            cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                           (commit_id, file, None, new_h, 'added', revision_path))
            rev_id = cursor.lastrowid
            
            new_content = read_server_file_content(revision_path)
            diff_html = generate_text_diff("", new_content)
            
            cursor.execute("INSERT INTO file_changes (revision_id, old_content, new_content, diff_output) VALUES (%s, %s, %s, %s)",
                           (rev_id, "", encrypt_text(new_content), encrypt_text(diff_html)))
                           
    mysql.connection.commit()
    
    # Write local metadata
    write_working_metadata(repo_path, repo_id, 0, 'main')
    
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
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
        
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    current_hashes = scan_directory(working_dir)
    
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    target_branch = request.args.get('branch')
    branch_to_diff = target_branch if target_branch else current_branch
    
    latest_commit = get_latest_commit(server_id, branch_to_diff)
    previous_hashes = get_previous_hashes(latest_commit['id'] if latest_commit else None)
    
    added, modified, deleted = detect_changes(current_hashes, previous_hashes, working_dir, storage_dir)
    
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
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    # 1. SVN Out of date check
    meta = read_working_metadata(working_dir)
    if not meta:
        meta = {"working_revision": 0, "current_branch": "main"}
        
    current_branch = meta.get('current_branch', 'main')
    target_branch = data.get('branch_name', current_branch)
        
    latest_commit = get_latest_commit(server_id, target_branch)
    if latest_commit and meta['working_revision'] < latest_commit['revision_number']:
        working_rev = meta['working_revision']
        cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND revision_number = %s", (server_id, working_rev))
        base_commit = cursor.fetchone()
        # Just reject the push and tell the user to pull first

        return jsonify({
            "success": False, 
            "message": f"Out of Date: Your working copy is at Revision {meta['working_revision']}, but the repository is at Revision {latest_commit['revision_number']}. Please pull/update changes first!"
        })
        
    current_hashes = scan_directory(working_dir)
    previous_hashes = get_previous_hashes(latest_commit['id'] if latest_commit else None)
    
    added, modified, deleted = detect_changes(current_hashes, previous_hashes, working_dir, storage_dir)
    
    selected_files = data.get('selected_files')
    if selected_files is not None:
        added = [f for f in added if f in selected_files]
        modified = [f for f in modified if f in selected_files]
        deleted = [f for f in deleted if f in selected_files]
        
        commit_hashes = previous_hashes.copy()
        for f in added + modified:
            commit_hashes[f] = current_hashes[f]
        for f in deleted:
            if f in commit_hashes:
                del commit_hashes[f]
    else:
        commit_hashes = current_hashes
    
    if not added and not modified and not deleted:
        return jsonify({"success": False, "message": "No changes to push."})
        
    new_rev_number = (latest_commit['revision_number'] + 1) if latest_commit else 1
    commit_hash = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
    
    # Create Snapshot
    all_current_files = list(commit_hashes.keys())
    objects_dir = store_files_in_objects(working_dir, storage_dir, all_current_files)
    
    # Save Commit
    parent_id = latest_commit['id'] if latest_commit else None
    merged_from = meta.get('merging_from_id')
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by, branch_name, parent_commit_id, merged_from_commit_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                   (server_id, new_rev_number, commit_message, commit_hash, session['user_id'], target_branch, parent_id, merged_from))
    commit_id = cursor.lastrowid
    
    # Update branch head
    cursor.execute("UPDATE branches SET head_revision = %s WHERE repo_id = %s AND branch_name = %s", (new_rev_number, server_id, target_branch))
    
    # Process Revisions and Diffs
    changes_to_process = []
    for f in added: changes_to_process.append((f, 'added'))
    for f in modified: changes_to_process.append((f, 'modified'))
    for f in deleted: changes_to_process.append((f, 'deleted'))
    
    for file, change_type in changes_to_process:
        new_h = commit_hashes.get(file, None)
        old_h = previous_hashes.get(file, None)
        
        revision_path = os.path.normpath(os.path.join(objects_dir, new_h)) if new_h else ""
        cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                       (commit_id, file, old_h, new_h, change_type, revision_path))
        rev_id = cursor.lastrowid
        
        # Generate diff for added and modified
        old_content = ""
        new_content = ""
        diff_html = ""
        
        if old_h:
            old_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, old_h)))
        if new_h:
            new_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, new_h)))
            
        if change_type == 'modified':
            diff_html = generate_text_diff(old_content, new_content)
        elif change_type == 'added':
            diff_html = generate_text_diff("", new_content)
        elif change_type == 'deleted':
            diff_html = generate_text_diff(old_content, "")
            
        cursor.execute("INSERT INTO file_changes (revision_id, old_content, new_content, diff_output) VALUES (%s, %s, %s, %s)",
                       (rev_id, encrypt_text(old_content), encrypt_text(new_content), encrypt_text(diff_html)))
                       
    mysql.connection.commit()
    
    # Update local working metadata
    if target_branch == current_branch:
        write_working_metadata(working_dir, server_id, new_rev_number, current_branch)
    
    # === Automatic Version Backup ===
    import zipfile
    import datetime
    from svn_core import encrypt_data
    
    cursor.execute("SELECT username FROM users WHERE id = %s", (session['user_id'],))
    user_row = cursor.fetchone()
    author_name = user_row['username'] if user_row else "unknown"
    
    date_str = datetime.datetime.now().strftime("%Y-%m-%d")
    backup_dir = os.path.join(storage_dir, 'backups')
    os.makedirs(backup_dir, exist_ok=True)
    
    zip_filename = f"backup_r{new_rev_number}_{author_name}_{date_str}.zip"
    zip_path = os.path.join(backup_dir, zip_filename)
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Add all files from the current snapshot (Encrypted)
        for file in current_hashes.keys():
            local_path = os.path.join(working_dir, file)
            if os.path.exists(local_path):
                with open(local_path, 'rb') as f:
                    content = f.read()
                encrypted_content = encrypt_data(content)
                zipf.writestr(file, encrypted_content)
                
        # Add version metadata info (Encrypted)
        version_info = f"Version ID: r{new_rev_number}\nName: {author_name}\nDate: {date_str}\nCommit Message: {commit_message}\n"
        encrypted_info = encrypt_data(version_info.encode('utf-8'))
        zipf.writestr('version_info.txt', encrypted_info)
    # ================================
    
    return jsonify({"success": True, "message": "Push successful."})

@app.route('/simulate_server_update', methods=['POST'])
@login_required
def simulate_server_update():
    data = request.json or {}
    repo_id = data.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    storage_path = repo['storage_path']
    objects_dir = os.path.join(storage_path, 'objects')
    
    cursor.execute("SELECT revision_number, id FROM commits WHERE repo_id = %s ORDER BY revision_number DESC LIMIT 1", (repo_id,))
    last_commit = cursor.fetchone()
    next_rev = (last_commit['revision_number'] + 1) if last_commit else 1
    
    import random
    new_content = f"Simulated server change at revision {next_rev}!\nRandom data: {random.randint(1000, 9999)}\nThis was pushed by a colleague.\n"
    new_hash = hashlib.sha256(new_content.encode('utf-8')).hexdigest()
    
    os.makedirs(objects_dir, exist_ok=True)
    with open(os.path.join(objects_dir, new_hash), 'wb') as f:
        f.write(encrypt_data(new_content.encode('utf-8')))
        
    commit_hash = hashlib.sha256(f"sim_{next_rev}_{repo_id}".encode('utf-8')).hexdigest()
    parent_id = last_commit['id'] if last_commit else None
    cursor.execute(
        "INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by, branch_name, parent_commit_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (repo_id, next_rev, "Simulated colleague commit", commit_hash, session['user_id'], 'main', parent_id)
    )
    commit_id = cursor.lastrowid
    
    file_name = "demo_file.txt"
    old_hash = None
    if last_commit:
        cursor.execute("SELECT new_hash FROM revisions WHERE commit_id = %s AND file_name = %s ORDER BY id DESC LIMIT 1", (last_commit['id'], file_name))
        old_rev = cursor.fetchone()
        if old_rev:
            old_hash = old_rev['new_hash']
            
    cursor.execute(
        "INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
        (commit_id, file_name, old_hash, new_hash, 'Modified' if old_hash else 'Added', file_name)
    )
    
    mysql.connection.commit()
    return jsonify({"success": True, "message": f"Successfully simulated incoming change at Revision {next_rev}!"})

@app.route('/pull', methods=['POST'])
@login_required
def pull():
    data = request.json or {}
    repo_id = data.get('repo_id')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
        
    # Get working copy revision and branch
    working_dir = repo['repo_path']
    
    if repo.get('server_repo_id'):
        cursor.execute("SELECT storage_path FROM repositories WHERE id = %s", (server_id,))
        server_repo = cursor.fetchone()
        storage_dir = server_repo['storage_path'] if server_repo else repo['storage_path']
    else:
        storage_dir = repo['storage_path']

    try:
        meta = read_working_metadata(working_dir)
        if not meta:
            meta = {"working_revision": 0, "current_branch": "main"}
            
        working_rev = meta['working_revision']
        current_branch = meta.get('current_branch', 'main')
        target_branch = data.get('branch_name', current_branch)
        target_revision = data.get('target_revision')
        
        if target_revision:
            cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND branch_name = %s AND revision_number = %s", (server_id, target_branch, target_revision))
            latest_commit = cursor.fetchone()
        else:
            latest_commit = get_latest_commit(server_id, target_branch)
            
        if not latest_commit:
            return jsonify({"success": False, "message": f"No commits found on branch {target_branch} for the requested revision."})
            
        if target_revision:
            # Hard reset using SVN objects
            latest_hashes = get_previous_hashes(latest_commit['id'])
            objects_dir = os.path.join(storage_dir, 'objects')
            
            import shutil
            for f in os.listdir(working_dir):
                if f not in {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build', '.svn_metadata.json'}:
                    full_path = os.path.join(working_dir, f)
                    if os.path.isfile(full_path):
                        os.remove(full_path)
                    elif os.path.isdir(full_path):
                        shutil.rmtree(full_path)
                        
            affected_files = []
            for file, hash_val in latest_hashes.items():
                dst = os.path.normpath(os.path.join(working_dir, file))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, hash_val)))
                with open(dst, 'w', newline='', encoding='utf-8') as f:
                    f.write(content)
                affected_files.append({"name": file, "status": "Restored"})
                
            write_working_metadata(working_dir, server_id, int(target_revision), target_branch)
            
            cursor.execute("INSERT INTO restore_logs (repo_id, restored_revision, restored_by) VALUES (%s, %s, %s)", 
                           (server_id, target_revision, session['user_id']))
            mysql.connection.commit()
            
            return jsonify({
                "success": True, 
                "message": f"Successfully restored working directory to Revision {target_revision}.",
                "affected_files": affected_files,
                "steps": {
                    "download": {"status": "success", "message": f"Fetched objects for revision {target_revision}"},
                    "update": {"status": "success", "message": "Cleared current working directory"},
                    "merge": {"status": "success", "message": "Extracted revision files"},
                    "sync": {"status": "success", "message": f"Restored project to Revision {target_revision}"}
                }
            })
        
        # === STEP 1: Download latest repository changes ===
        # Fetch latest server commit details and file hashes
        cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND branch_name = %s AND revision_number = %s", (server_id, current_branch, working_rev))
        base_commit = cursor.fetchone()
        
        base_hashes = get_previous_hashes(base_commit['id']) if base_commit else {}
        latest_hashes = get_previous_hashes(latest_commit['id'])
        current_hashes = scan_directory(working_dir)
        
        step_download_msg = f"Downloaded changes from Revision {working_rev} to Revision {latest_commit['revision_number']}"
        
        # === STEP 2 & 3: Update + Conflict Detection ===
        # For conflicting files (modified both locally AND on server): show <<<<<<< .mine / >>>>>>> .theirs markers
        # For non-conflicting files: server code overwrites local
        conflicts, overwrites = detect_update_conflicts(current_hashes, base_hashes, latest_hashes)
        
        true_conflicts = []
        merged_files = []
        objects_dir = os.path.join(storage_dir, 'objects')
        latest_rev = latest_commit['revision_number'] if latest_commit else 0
        
        # First, handle conflicting files
        for file in conflicts:
            dst = os.path.normpath(os.path.join(working_dir, file))
            local_content = read_file_content(dst)
            
            base_hash = base_hashes.get(file)
            base_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, base_hash))) if base_hash else ""
            
            latest_hash = latest_hashes.get(file)
            server_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, latest_hash))) if latest_hash else ""
            
            if local_content != server_content:
                from svn_core import merge3
                merged_text, has_conflict = merge3(base_content, local_content, server_content, str(latest_rev))
                
                if has_conflict:
                    true_conflicts.append(file)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    
                    # Write the inline conflict markers to the user's working file
                    with open(dst, 'w', newline='', encoding='utf-8') as f: f.write(merged_text)
                else:
                    # `merge3` successfully auto-merged without conflict markers
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, 'w', newline='', encoding='utf-8') as f: f.write(merged_text)
                    merged_files.append(file)
            else:
                # identical, just consider it safely updated (no action needed)
                merged_files.append(file)
        
        # Now handle non-conflicting files: overwrite local with server's code
        updated_count = 0
        deleted_count = 0
        affected_files = []
        
        for file, latest_hash in latest_hashes.items():
            dst = os.path.normpath(os.path.join(working_dir, file))
            if file in true_conflicts:
                affected_files.append({"file": file, "status": "C"})
                updated_count += 1
            elif file in merged_files:
                affected_files.append({"file": file, "status": "G"})
                updated_count += 1
            else:
                # Non-conflicting: overwrite with server's latest
                if latest_hash != current_hashes.get(file) or not os.path.exists(dst):
                    src = os.path.join(objects_dir, latest_hash)
                    restore_file_from_objects(src, dst)
                    status = "A" if file not in base_hashes else "U"
                    affected_files.append({"file": file, "status": status})
                    updated_count += 1
    
        # Delete files deleted on server
        for file in base_hashes:
            if file not in latest_hashes:
                dst = os.path.normpath(os.path.join(working_dir, file))
                if os.path.exists(dst):
                    try:
                        os.remove(dst)
                        deleted_count += 1
                        affected_files.append({"file": file, "status": "D"})
                    except Exception:
                        pass
    
        step_update_msg = f"Updated {updated_count} file(s), deleted {deleted_count} file(s)"
        if true_conflicts:
            step_merge_msg = f"Conflicts found in {len(true_conflicts)} file(s) - check <<<<<<< .mine markers"
        elif merged_files:
            step_merge_msg = f"Auto-merged {len(merged_files)} file(s) cleanly"
        else:
            step_merge_msg = "No merges needed"
        
        # === STEP 4: Sync your project with server ===
        # Update working copy metadata ONLY if pulling from the current branch. 
        # If merging from another branch, we leave working_rev as is so it acts as local modifications.
        if target_branch == current_branch:
            write_working_metadata(working_dir, server_id, latest_commit['revision_number'], current_branch)
            step_sync_msg = f"Synced project to Revision {latest_commit['revision_number']} on branch {current_branch}"
        else:
            step_sync_msg = f"Merged branch {target_branch} into {current_branch} without committing. Please Push to finalize merge."
        
        msg = f"Pull completed. Updated to Revision {latest_commit['revision_number']}.<br><br>"
        msg += "<b>Steps Performed:</b><br>"
        msg += "1. Download latest repository changes<br>"
        msg += "2. Update your local working folder<br>"
        msg += "3. Merge non-conflicting changes<br>"
        msg += "4. Sync your project with server"
        
        if not affected_files and working_rev >= latest_commit['revision_number'] and target_branch == current_branch:
            return jsonify({
                "success": True, 
                "message": "Already up-to-date.",
                "affected_files": [],
                "steps": {
                    "download": {"status": "success", "message": f"Already up-to-date (Revision {working_rev})"},
                    "update": {"status": "success", "message": "No files needed update"},
                    "merge": {"status": "success", "message": "No merges required"},
                    "sync": {"status": "success", "message": "Already synced with server"}
                }
            })
    
        return jsonify({
            "success": True, 
            "message": msg,
            "affected_files": affected_files,
            "steps": {
                "download": {"status": "success", "message": step_download_msg},
                "update": {"status": "success", "message": step_update_msg},
                "merge": {"status": "success", "message": step_merge_msg},
                "sync": {"status": "success", "message": step_sync_msg}
            }
        })
    except Exception as e:
        import traceback
        with open('error_log.txt', 'a') as f:
            f.write(traceback.format_exc() + '\n')
            
        import glob
        import zipfile
        import shutil
        from svn_core import decrypt_data
        
        backup_dir = os.path.join(storage_dir, 'backups')
        backups = glob.glob(os.path.join(backup_dir, '*.zip'))
        if backups:
            latest_backup = max(backups, key=os.path.getctime)
            try:
                # Clear existing working directory except ignored files
                for f in os.listdir(working_dir):
                    if f not in {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build', '.svn_metadata.json'}:
                        full_path = os.path.join(working_dir, f)
                        if os.path.isfile(full_path):
                            os.remove(full_path)
                        elif os.path.isdir(full_path):
                            shutil.rmtree(full_path)
                            
                # Now extract and decrypt
                with zipfile.ZipFile(latest_backup, 'r') as zipf:
                    for file_info in zipf.infolist():
                        if file_info.filename == 'version_info.txt':
                            continue
                        encrypted_content = zipf.read(file_info.filename)
                        decrypted_content = decrypt_data(encrypted_content)
                        out_path = os.path.normpath(os.path.join(working_dir, file_info.filename))
                        os.makedirs(os.path.dirname(out_path), exist_ok=True)
                        with open(out_path, 'wb') as f:
                            f.write(decrypted_content)
                            
                return jsonify({
                    "success": False, 
                    "message": f"Pull failed due to an error: {str(e)}.<br><br><b>Your working directory has been safely restored from the latest secure backup.</b>"
                })
            except Exception as restore_e:
                return jsonify({
                    "success": False, 
                    "message": f"Pull failed ({str(e)}). Additionally, restoring from backup failed: {str(restore_e)}"
                })
        else:
            return jsonify({
                "success": False, 
                "message": f"Pull failed due to an error: {str(e)}.<br>No backups were found to restore."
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
        
    storage_dir = repo['storage_path']
    working_dir = repo['repo_path']
    
    # Clear working directory except ignored files (basic implementation)
    for f in os.listdir(working_dir):
        if f not in {'.git', 'node_modules', 'venv', '__pycache__', '.idea', 'dist', 'build', '.svn_metadata.json'}:
            full_path = os.path.join(working_dir, f)
            if os.path.isfile(full_path):
                os.remove(full_path)
            elif os.path.isdir(full_path):
                shutil.rmtree(full_path)
                
    # Copy from content-addressable storage
    objects_dir = os.path.join(storage_dir, 'objects')
    file_hashes = get_previous_hashes(commit['id'])
    for file, f_hash in file_hashes.items():
        src = os.path.normpath(os.path.join(objects_dir, f_hash))
        dst = os.path.normpath(os.path.join(working_dir, file))
        restore_file_from_objects(src, dst)
            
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
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    server_id = repo['server_repo_id'] if repo and repo.get('server_repo_id') else repo_id
    
    cursor.execute('''
        SELECT c.*, u.username 
        FROM commits c 
        LEFT JOIN users u ON c.committed_by = u.id 
        WHERE c.repo_id = %s 
        ORDER BY c.revision_number DESC
    ''', (server_id,))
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
    for c in changes:
        c['diff_output'] = decrypt_text(c['diff_output'])
    
    return jsonify({"success": True, "changes": changes})

@app.route('/repository_status')
@login_required
def repository_status():
    repo_id = request.args.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    
    working_dir = repo['repo_path']
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    latest_commit = get_latest_commit(server_id, current_branch)
    return jsonify({"success": True, "latest_revision": latest_commit['revision_number'] if latest_commit else 0})

@app.route('/pending_diff')
@login_required
def pending_diff():
    repo_id = request.args.get('repo_id')
    file_name = request.args.get('file')
    status = request.args.get('status', 'Modified')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
        
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    latest_commit = get_latest_commit(server_id, current_branch)
    clean_file_name = file_name.lstrip('/\\')
    new_file_path = os.path.normpath(os.path.join(working_dir, clean_file_name))
    
    old_content = ""
    new_content = ""
    
    mine_file_path = new_file_path + ".mine"
    if os.path.exists(mine_file_path):
        new_content = read_file_content(mine_file_path)
    elif os.path.exists(new_file_path):
        new_content = read_file_content(new_file_path)
        
    if latest_commit:
        latest_hashes = get_previous_hashes(latest_commit['id'])
        old_hash = latest_hashes.get(clean_file_name)
        if old_hash:
            old_file_path = os.path.normpath(os.path.join(storage_dir, 'objects', old_hash))
            if os.path.exists(old_file_path):
                old_content = read_server_file_content(old_file_path)
        
    latest_rev = latest_commit['revision_number'] if latest_commit else 0
    if status == 'Added':
        from_desc = 'Server File (New file - does not exist on Server)'
        to_desc = f'My Code (Local - {file_name})'
    elif status == 'Deleted':
        from_desc = f'Server File (Revision {latest_rev} - {file_name})'
        to_desc = 'My Code (Deleted file - does not exist locally)'
    else:
        from_desc = f'Server File (Revision {latest_rev} - {file_name})'
        to_desc = f'My Code (Local - {file_name})'
        
    diff_html = generate_text_diff(old_content, new_content, from_desc=from_desc, to_desc=to_desc)
    raw_content = ""
    if os.path.exists(new_file_path):
        raw_content = read_file_content(new_file_path)
    return jsonify({
        "success": True, 
        "diff": diff_html, 
        "raw_conflict_content": raw_content,
        "mine_content": new_content,
        "theirs_content": old_content
    })

@app.route('/save_resolved_file', methods=['POST'])
@login_required
def save_resolved_file():
    data = request.get_json() or {}
    repo_id = data.get('repo_id')
    file_name = data.get('file')
    resolved_content = data.get('content', '')
    
    if not repo_id or not file_name:
        return jsonify({"success": False, "message": "Missing repository ID or file name"})
        
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repository not found"})
        
    working_dir = repo['repo_path']
    clean_file_name = file_name.lstrip('/\\')
    dst = os.path.normpath(os.path.join(working_dir, clean_file_name))
    
    # Save the resolved content
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', newline='', encoding='utf-8') as f:
        f.write(resolved_content)
        
    # Get metadata to find revisions for cleanup
    metadata = read_working_metadata(working_dir)
    working_rev = metadata.get('working_revision', 0)
    current_branch = metadata.get('current_branch', 'main') if metadata else 'main'
    
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    latest_commit = get_latest_commit(server_id, current_branch)
    latest_rev = latest_commit['revision_number'] if latest_commit else 0
    
    # Clean up SVN conflict helper files for this file
    for suffix in ['.mine', f'.r{working_rev}', f'.r{latest_rev}']:
        temp_file = dst + suffix
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except Exception:
                pass
                
    # Check if there are any remaining conflicts
    remaining_conflicts = []
    for root, _, files in os.walk(working_dir):
        for f in files:
            if f.endswith('.mine'):
                rel = os.path.relpath(os.path.join(root, f), working_dir)
                original_rel = rel[:-5].replace('\\', '/')
                remaining_conflicts.append(original_rel)
                
    # If all resolved, update local working metadata to the latest revision
    all_resolved = len(remaining_conflicts) == 0
    if all_resolved:
        meta = read_working_metadata(working_dir)
        current_branch = meta.get('current_branch', 'main') if meta else 'main'
        write_working_metadata(working_dir, repo_id, latest_rev, current_branch)
        
    return jsonify({
        "success": True,
        "all_resolved": all_resolved,
        "message": "File resolved successfully." if not all_resolved else f"All conflicts resolved. Updated to Revision {latest_rev}."
    })

@app.route('/compare_file')
@login_required
def compare_file():
    repo_id = request.args.get('repo_id')
    file_name = request.args.get('file')
    status = request.args.get('status', 'Modified')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return "Repository not found", 404
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    latest_commit = get_latest_commit(server_id, current_branch)
    clean_file_name = file_name.lstrip('/\\')
    new_file_path = os.path.normpath(os.path.join(working_dir, clean_file_name))
    
    old_content = ""
    new_content = ""
    
    if os.path.exists(new_file_path):
        new_content = read_file_content(new_file_path)
        
    if latest_commit:
        latest_hashes = get_previous_hashes(latest_commit['id'])
        old_hash = latest_hashes.get(clean_file_name)
        if old_hash:
            old_file_path = os.path.normpath(os.path.join(storage_dir, 'objects', old_hash))
            if os.path.exists(old_file_path):
                old_content = read_server_file_content(old_file_path)
        
    latest_rev = latest_commit['revision_number'] if latest_commit else 0
    if status == 'Added':
        from_desc = 'Server File (New file - does not exist on Server)'
        to_desc = f'My Code (Local - {file_name})'
    elif status == 'Deleted':
        from_desc = f'Server File (Revision {latest_rev} - {file_name})'
        to_desc = 'My Code (Deleted file - does not exist locally)'
    else:
        from_desc = f'Server File (Revision {latest_rev} - {file_name})'
        to_desc = f'My Code (Local - {file_name})'
        
    diff_html = generate_text_diff(old_content, new_content, from_desc=from_desc, to_desc=to_desc)
    return render_template('diff_view.html', repo=repo, file_name=file_name, status=status, diff_html=diff_html)

@app.route('/resolve_push_conflicts')
@login_required
def resolve_push_conflicts():
    return resolve_conflicts()

@app.route('/resolve_conflicts')
@login_required
def resolve_conflicts():
    repo_id = request.args.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return "Repository not found", 404
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    latest_commit = get_latest_commit(server_id, current_branch)
    
    meta = read_working_metadata(working_dir)
    working_rev = meta['working_revision'] if meta else 0
    
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND revision_number = %s", (server_id, working_rev))
    base_commit = cursor.fetchone()
    
    base_hashes = get_previous_hashes(base_commit['id']) if base_commit else {}
    latest_hashes = get_previous_hashes(latest_commit['id']) if latest_commit else {}
    current_hashes = scan_directory(working_dir)
    
    conflicts, _ = detect_update_conflicts(current_hashes, base_hashes, latest_hashes)
    
    if not conflicts:
        return redirect(url_for('repository', repo_id=repo_id))
        
    return render_template('resolve_conflicts.html', repo=repo, conflicts=conflicts)

@app.route('/incoming_changes')
@login_required
def incoming_changes():
    repo_id = request.args.get('repo_id')
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    meta = read_working_metadata(working_dir)
    if not meta:
        meta = {"working_revision": 0, "current_branch": "main"}
        
    current_branch = meta.get('current_branch', 'main')
    
    latest_commit = get_latest_commit(server_id, current_branch)
    if not latest_commit:
        return jsonify({"success": True, "changes": [], "latest_revision": 0, "working_revision": meta['working_revision']})
        
    cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND revision_number = %s AND branch_name = %s", (server_id, meta['working_revision'], current_branch))
    base_commit = cursor.fetchone()
    
    base_hashes = get_previous_hashes(base_commit['id']) if base_commit else {}
    latest_hashes = get_previous_hashes(latest_commit['id'])
    current_hashes = scan_directory(working_dir)
    
    conflicts, overwrites = detect_update_conflicts(current_hashes, base_hashes, latest_hashes)
    
    changes = []
    for file, latest_hash in latest_hashes.items():
        base_hash = base_hashes.get(file)
        if latest_hash != base_hash:
            status = "Modified" if base_hash else "Added"
            color = "orange" if status == "Modified" else "green"
            if file in conflicts:
                status = "Conflict"
                color = "red"
            changes.append({"file": file, "status": status, "color": color})
            
    for file in base_hashes:
        if file not in latest_hashes:
            status = "Deleted"
            color = "red"
            if file in conflicts:
                status = "Conflict"
            changes.append({"file": file, "status": status, "color": color})
            
    return jsonify({
        "success": True, 
        "changes": changes, 
        "latest_revision": latest_commit['revision_number'],
        "working_revision": meta['working_revision']
    })

@app.route('/incoming_diff')
@login_required
def incoming_diff():
    repo_id = request.args.get('repo_id')
    file_name = request.args.get('file')
    target_revision = request.args.get('target_revision')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    meta = read_working_metadata(working_dir)
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    if target_revision:
        cursor.execute("SELECT * FROM commits WHERE repo_id = %s AND branch_name = %s AND revision_number = %s", (server_id, current_branch, target_revision))
        latest_commit = cursor.fetchone()
    else:
        latest_commit = get_latest_commit(server_id, current_branch)
        
    if not latest_commit:
        return jsonify({"success": False, "message": "No commits found for the requested revision"})
        
    clean_file_name = file_name.lstrip('/\\')
    latest_hashes = get_previous_hashes(latest_commit['id'])
    latest_hash = latest_hashes.get(clean_file_name)
    
    repo_content = ""
    if latest_hash:
        repo_file_path = os.path.normpath(os.path.join(storage_dir, 'objects', latest_hash))
        if os.path.exists(repo_file_path):
            repo_content = read_server_file_content(repo_file_path)
            
    local_file_path = os.path.normpath(os.path.join(working_dir, clean_file_name))
    local_content = read_file_content(local_file_path) if os.path.exists(local_file_path) else ""
    
    diff_html = generate_text_diff(local_content, repo_content, from_desc='Your Local Working Copy', to_desc='Incoming Latest committed')
    return jsonify({"success": True, "diff": diff_html})


@app.route('/create_branch', methods=['POST'])
@login_required
def create_branch():
    data = request.json
    repo_id = data.get('repo_id')
    new_branch = data.get('branch_name')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo: return jsonify({"success": False, "message": "Repo not found"})
        
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    
    meta = read_working_metadata(repo['repo_path'])
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    cursor.execute("SELECT * FROM branches WHERE repo_id = %s AND branch_name = %s", (server_id, new_branch))
    if cursor.fetchone():
        return jsonify({"success": False, "message": "Branch already exists"})
        
    latest_commit = get_latest_commit(server_id, current_branch)
    if not latest_commit:
        return jsonify({"success": False, "message": "No commits on current branch to branch from"})
        
    new_rev = latest_commit['revision_number'] + 1
    commit_hash = hashlib.sha256(f"branch_{new_branch}_{uuid.uuid4()}".encode()).hexdigest()
    
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by, branch_name, parent_commit_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                   (server_id, new_rev, f"Created branch {new_branch} from {current_branch}", commit_hash, session['user_id'], new_branch, latest_commit['id']))
    
    cursor.execute("INSERT INTO branches (repo_id, branch_name, head_revision) VALUES (%s, %s, %s)", (server_id, new_branch, new_rev))
    mysql.connection.commit()
    
    return jsonify({"success": True, "message": f"Branch {new_branch} created successfully!"})

@app.route('/switch_branch', methods=['POST'])
@login_required
def switch_branch():
    data = request.json
    repo_id = data.get('repo_id')
    target_branch = data.get('branch_name')
    
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo: return jsonify({"success": False, "message": "Repo not found"})
    
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']
    working_dir = repo['repo_path']
    storage_dir = repo['storage_path']
    
    cursor.execute("SELECT * FROM branches WHERE repo_id = %s AND branch_name = %s", (server_id, target_branch))
    if not cursor.fetchone():
        return jsonify({"success": False, "message": "Branch does not exist"})
        
    target_commit = get_latest_commit(server_id, target_branch)
    if not target_commit:
        return jsonify({"success": False, "message": "Target branch has no commits"})
        
    target_hashes = get_previous_hashes(target_commit['id'])
    
    current_meta = read_working_metadata(working_dir)
    current_branch = current_meta.get('current_branch', 'main') if current_meta else 'main'
    curr_commit = get_latest_commit(server_id, current_branch)
    curr_hashes = get_previous_hashes(curr_commit['id'] if curr_commit else None)
    
    objects_dir = os.path.join(storage_dir, 'objects')
    if repo.get('server_repo_id'):
        cursor.execute("SELECT storage_path FROM repositories WHERE id = %s", (server_id,))
        server_repo = cursor.fetchone()
        objects_dir = os.path.join(server_repo['storage_path'], 'objects') if server_repo else objects_dir

    for f in curr_hashes:
        if f not in target_hashes:
            p = os.path.join(working_dir, f)
            if os.path.exists(p):
                os.remove(p)
                
    for f, h in target_hashes.items():
        dst = os.path.join(working_dir, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        content = read_server_file_content(os.path.join(objects_dir, h))
        with open(dst, 'w', newline='', encoding='utf-8') as file_obj:
            file_obj.write(content)
            
    write_working_metadata(working_dir, server_id, target_commit['revision_number'], target_branch)
    
    return jsonify({"success": True, "message": f"Switched to branch {target_branch}"})

@app.route('/merge_branch', methods=['POST'])
@login_required
def merge_branch():
    data = request.json or {}
    repo_id = data.get('repo_id')
    source_branch = data.get('source_branch')
    target_branch = data.get('target_branch')
    if not source_branch or not target_branch:
        return jsonify({"success": False, "message": "source_branch and target_branch required"})

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM repositories WHERE id = %s", (repo_id,))
    repo = cursor.fetchone()
    if not repo:
        return jsonify({"success": False, "message": "Repo not found"})
    server_id = repo['server_repo_id'] if repo.get('server_repo_id') else repo['id']

    # Get latest commits for source and target branches
    latest_source = get_latest_commit(server_id, source_branch)
    latest_target = get_latest_commit(server_id, target_branch)
    if not latest_source or not latest_target:
        return jsonify({"success": False, "message": "Missing commits on one of the branches"})

    # Get file hash maps
    source_hashes = get_previous_hashes(latest_source['id'])
    target_hashes = get_previous_hashes(latest_target['id'])
    
    # Find common ancestor (base commit)
    source_chain = get_commit_chain(latest_source['id'])
    target_chain = get_commit_chain(latest_target['id'])
    
    base_commit_id = None
    for c_id in source_chain:
        if c_id in target_chain:
            base_commit_id = c_id
            break
            
    if base_commit_id == latest_source['id']:
        return jsonify({"success": True, "message": f"Branch '{source_branch}' is already completely merged into '{target_branch}'. No action needed!"})
        
    base_hashes = get_previous_hashes(base_commit_id) if base_commit_id else {}
    
    objects_dir = os.path.join(repo['storage_path'], 'objects')
    if repo.get('server_repo_id'):
        cursor.execute("SELECT storage_path FROM repositories WHERE id = %s", (server_id,))
        server_repo = cursor.fetchone()
        objects_dir = os.path.join(server_repo['storage_path'], 'objects') if server_repo else objects_dir
        
    from svn_core import merge3

    merged_files = []
    conflicts = []
    
    # Proper 3-way merge logic
    all_files = set(source_hashes.keys()).union(target_hashes.keys())
    for file in all_files:
        s_hash = source_hashes.get(file)
        t_hash = target_hashes.get(file)
        b_hash = base_hashes.get(file)
        
        if s_hash == t_hash:
            # Same in both
            if s_hash: merged_files.append((file, s_hash))
        elif s_hash == b_hash:
            # Unchanged in source, changed in target (accept target)
            if t_hash: merged_files.append((file, t_hash))
        elif t_hash == b_hash:
            # Unchanged in target, changed in source (accept source)
            if s_hash: merged_files.append((file, s_hash))
        else:
            # Changed in both differently -> CONFLICT
            conflicts.append(file)
            
    if conflicts:
        working_dir = repo['repo_path']
        # Clear existing workspace to avoid stale files
        from svn_core import scan_directory, restore_file_from_objects, read_server_file_content, write_working_metadata
        curr_hashes = scan_directory(working_dir)
        for f in curr_hashes:
            p = os.path.normpath(os.path.join(working_dir, f))
            if os.path.exists(p): os.remove(p)
            
        # Write cleanly merged files
        for f, h in merged_files:
            dst = os.path.normpath(os.path.join(working_dir, f))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            restore_file_from_objects(os.path.normpath(os.path.join(objects_dir, h)), dst)
            
        # Write conflicting files with markers
        for f in conflicts:
            s_h = source_hashes.get(f)
            t_h = target_hashes.get(f)
            b_h = base_hashes.get(f)
            
            s_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, s_h))) if s_h else ""
            t_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, t_h))) if t_h else ""
            b_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, b_h))) if b_h else ""
            
            # target is 'mine', source is 'theirs'
            merged_text, _ = merge3(b_content, t_content, s_content) 
            
            dst = os.path.normpath(os.path.join(working_dir, f))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'w', encoding='utf-8', newline='') as f_obj:
                f_obj.write(merged_text)
                
        write_working_metadata(working_dir, server_id, latest_target['revision_number'], target_branch, merging_from_id=latest_source['id'])

        return jsonify({
            "success": False, 
            "status": "conflict_injected", 
            "message": "Conflicts injected into your local files! Open them in your editor to remove the markers, save, and Push the changes to finish the merge.",
            "conflicts": conflicts
        })

    # Create a new commit on target branch containing merged files
    new_rev = latest_target['revision_number'] + 1
    commit_hash = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
    parent_id = latest_target['id']
    cursor.execute("INSERT INTO commits (repo_id, revision_number, commit_message, commit_hash, committed_by, branch_name, parent_commit_id, merged_from_commit_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                   (server_id, new_rev, f"Merge {source_branch} into {target_branch}", commit_hash, session['user_id'], target_branch, parent_id, latest_source['id']))
    commit_id = cursor.lastrowid
    
    for file, new_h in merged_files:
        old_h = target_hashes.get(file)
        if old_h == new_h:
            continue  # No changes for this file

        change_type = "added" if not old_h else "modified"
        cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                       (commit_id, file, old_h, new_h, change_type, os.path.join(objects_dir, new_h)))
                       
        rev_id = cursor.lastrowid
        
        old_content = ""
        new_content = ""
        if old_h:
            old_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, old_h)))
        if new_h:
            new_content = read_server_file_content(os.path.normpath(os.path.join(objects_dir, new_h)))
            
        diff_html = generate_text_diff(old_content, new_content)
        cursor.execute("INSERT INTO file_changes (revision_id, old_content, new_content, diff_output) VALUES (%s, %s, %s, %s)",
                       (rev_id, encrypt_text(old_content), encrypt_text(new_content), encrypt_text(diff_html)))
                       
    # Handle deleted files
    for file in target_hashes:
        if file not in dict(merged_files):
            cursor.execute("INSERT INTO revisions (commit_id, file_name, old_hash, new_hash, change_type, revision_path) VALUES (%s, %s, %s, %s, %s, %s)",
                           (commit_id, file, target_hashes[file], None, 'deleted', None))
                           
    cursor.execute("UPDATE branches SET head_revision = %s WHERE repo_id = %s AND branch_name = %s", (new_rev, server_id, target_branch))
    mysql.connection.commit()
    
    # Auto-sync local working directory if we are currently on the target branch
    meta = read_working_metadata(repo['repo_path'])
    current_branch = meta.get('current_branch', 'main') if meta else 'main'
    
    if current_branch == target_branch:
        working_dir = repo['repo_path']
        for file, new_h in merged_files:
            dst = os.path.normpath(os.path.join(working_dir, file))
            src = os.path.normpath(os.path.join(objects_dir, new_h))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            restore_file_from_objects(src, dst)
        write_working_metadata(working_dir, server_id, new_rev, current_branch)
        
    return jsonify({"success": True, "message": f"Merged {source_branch} into {target_branch} successfully."})

if __name__ == '__main__':
    app.run(debug=True)



