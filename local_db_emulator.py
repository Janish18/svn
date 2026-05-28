import os
import json
import datetime

DB_FILE = r"d:\v_labs _imporatant_file\svn\local_db.json"

def load_db():
    if not os.path.exists(DB_FILE):
        data = {
            "users": [],
            "repositories": [],
            "commits": [],
            "revisions": [],
            "file_changes": [],
            "restore_logs": []
        }
        save_db(data)
        return data
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {
            "users": [],
            "repositories": [],
            "commits": [],
            "revisions": [],
            "file_changes": [],
            "restore_logs": []
        }

def save_db(data):
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print("Failed to save local JSON DB:", e)

class LocalDBConnection:
    def cursor(self):
        return LocalDBCursor()
        
    def commit(self):
        pass
        
    def close(self):
        pass

class LocalDBCursor:
    def __init__(self):
        self.lastrowid = 0
        self._results = []
        self._index = 0
        
    def execute(self, query, params=None):
        if params is None:
            params = ()
        elif not isinstance(params, (list, tuple)):
            params = (params,)
            
        # Normalize whitespace in query
        query_norm = " ".join(query.strip().split()).lower()
        db = load_db()
        self._results = []
        self._index = 0
        
        # 1. users
        if "select * from users where username = %s" in query_norm or "select * from users where username=%s" in query_norm:
            username = params[0]
            for u in db["users"]:
                if u["username"] == username:
                    self._results.append(u)
                    break
        elif "insert into users" in query_norm:
            username, pw_hash = params[0], params[1]
            new_id = len(db["users"]) + 1
            user_rec = {
                "id": new_id,
                "username": username,
                "password_hash": pw_hash
            }
            db["users"].append(user_rec)
            self.lastrowid = new_id
            save_db(db)
            
        # 2. repositories
        elif "select * from repositories where created_by = %s" in query_norm:
            user_id = params[0]
            for r in db["repositories"]:
                if r["created_by"] == user_id:
                    self._results.append(r)
            # sort by created_at desc (emulate order)
            self._results.reverse()
        elif "select * from repositories where id = %s and created_by = %s" in query_norm:
            r_id, user_id = params[0], params[1]
            for r in db["repositories"]:
                if r["id"] == int(r_id) and r["created_by"] == int(user_id):
                    self._results.append(r)
                    break
        elif "select * from repositories where id = %s" in query_norm:
            r_id = params[0]
            for r in db["repositories"]:
                if r["id"] == int(r_id):
                    self._results.append(r)
                    break
        elif "insert into repositories" in query_norm:
            name, path, storage, user_id = params[0], params[1], params[2], params[3]
            new_id = len(db["repositories"]) + 1
            repo_rec = {
                "id": new_id,
                "repo_name": name,
                "repo_path": path,
                "storage_path": storage,
                "created_by": user_id,
                "created_at": str(datetime.datetime.now())
            }
            db["repositories"].append(repo_rec)
            self.lastrowid = new_id
            save_db(db)
            
        # 3. commits
        elif "select * from commits where repo_id = %s order by revision_number desc limit 1" in query_norm:
            repo_id = params[0]
            matched = [c for c in db["commits"] if c["repo_id"] == int(repo_id)]
            if matched:
                matched.sort(key=lambda x: x["revision_number"], reverse=True)
                self._results.append(matched[0])
        elif "select * from commits where repo_id = %s order by revision_number desc" in query_norm:
            repo_id = params[0]
            matched = [c for c in db["commits"] if c["repo_id"] == int(repo_id)]
            matched.sort(key=lambda x: x["revision_number"], reverse=True)
            self._results = matched
        elif "select * from commits where repo_id = %s and revision_number = %s" in query_norm:
            repo_id, rev_num = params[0], params[1]
            for c in db["commits"]:
                if c["repo_id"] == int(repo_id) and c["revision_number"] == int(rev_num):
                    self._results.append(c)
                    break
        elif "insert into commits" in query_norm:
            repo_id, rev_num, msg, commit_hash, user_id = params[0], params[1], params[2], params[3], params[4]
            new_id = len(db["commits"]) + 1
            commit_rec = {
                "id": new_id,
                "repo_id": int(repo_id),
                "revision_number": int(rev_num),
                "commit_message": msg,
                "commit_hash": commit_hash,
                "committed_by": int(user_id),
                "committed_at": str(datetime.datetime.now())
            }
            db["commits"].append(commit_rec)
            self.lastrowid = new_id
            save_db(db)
            
        # 4. revisions
        elif "select * from revisions where commit_id = %s" in query_norm:
            commit_id = params[0]
            self._results = [r for r in db["revisions"] if r["commit_id"] == int(commit_id)]
        elif "insert into revisions" in query_norm:
            commit_id, file_name, old_h, new_h, chg_type, rev_path = params[0], params[1], params[2], params[3], params[4], params[5]
            new_id = len(db["revisions"]) + 1
            rev_rec = {
                "id": new_id,
                "commit_id": int(commit_id),
                "file_name": file_name,
                "old_hash": old_h,
                "new_hash": new_h,
                "change_type": chg_type,
                "revision_path": rev_path
            }
            db["revisions"].append(rev_rec)
            self.lastrowid = new_id
            save_db(db)
            
        # 5. file_changes
        elif "insert into file_changes" in query_norm:
            rev_id, old_c, new_c, diff_out = params[0], params[1], params[2], params[3]
            new_id = len(db["file_changes"]) + 1
            fc_rec = {
                "id": new_id,
                "revision_id": int(rev_id),
                "old_content": old_c,
                "new_content": new_c,
                "diff_output": diff_out
            }
            db["file_changes"].append(fc_rec)
            self.lastrowid = new_id
            save_db(db)
            
        # 6. Joins and special queries
        elif "revisions r join file_changes fc" in query_norm:
            commit_id = params[0]
            # SELECT r.file_name, r.change_type, fc.diff_output FROM revisions r JOIN file_changes fc ON r.id = fc.revision_id WHERE r.commit_id = %s
            revs = [r for r in db["revisions"] if r["commit_id"] == int(commit_id)]
            for r in revs:
                fcs = [fc for fc in db["file_changes"] if fc["revision_id"] == r["id"]]
                diff_out = fcs[0]["diff_output"] if fcs else ""
                self._results.append({
                    "file_name": r["file_name"],
                    "change_type": r["change_type"],
                    "diff_output": diff_out
                })
        elif "commits c join repositories r" in query_norm:
            commit_id = params[0]
            # SELECT c.commit_hash, r.storage_path FROM commits c JOIN repositories r ON c.repo_id = r.id WHERE c.id = %s
            for c in db["commits"]:
                if c["id"] == int(commit_id):
                    for r in db["repositories"]:
                        if r["id"] == c["repo_id"]:
                            self._results.append({
                                "commit_hash": c["commit_hash"],
                                "storage_path": r["storage_path"]
                            })
                            break
                    break
        elif "insert into restore_logs" in query_norm:
            repo_id, rest_rev, user_id = params[0], params[1], params[2]
            new_id = len(db["restore_logs"]) + 1
            log_rec = {
                "id": new_id,
                "repo_id": int(repo_id),
                "restored_revision": int(rest_rev),
                "restored_by": int(user_id),
                "restored_at": str(datetime.datetime.now())
            }
            db["restore_logs"].append(log_rec)
            self.lastrowid = new_id
            save_db(db)
            
    def fetchone(self):
        if self._index < len(self._results):
            row = self._results[self._index]
            self._index += 1
            return row
        return None
        
    def fetchall(self):
        rows = self._results[self._index:]
        self._index = len(self._results)
        return rows
