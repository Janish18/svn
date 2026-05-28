import os
import re

app_path = r"d:\v_labs _imporatant_file\svn\app.py"

with open(app_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

start_idx = -1
end_idx = -1

for i, line in enumerate(lines):
    if "meta = read_working_metadata(working_dir)" in line and "if not meta:" in lines[i+1]:
        # We need the one in pull(), around line 574
        if 500 < i < 600:
            start_idx = i
            break

for i in range(start_idx, len(lines)):
    if "return jsonify({" in lines[i] and "success\": True" in lines[i+1]:
        # Look for the end of this jsonify call
        for j in range(i, len(lines)):
            if "    })" in lines[j] and "@app.route" in lines[j+2]:
                end_idx = j
                break
        if end_idx != -1:
            break

if start_idx == -1 or end_idx == -1:
    print(f"Failed to find indices: start={start_idx}, end={end_idx}")
    exit(1)

print(f"Found indices: {start_idx} to {end_idx}")

new_lines = lines[:start_idx]
new_lines.append("    try:\n")

for i in range(start_idx, end_idx + 1):
    new_lines.append("    " + lines[i])

new_lines.append("""    except Exception as e:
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
""")

new_lines.extend(lines[end_idx+1:])

with open(app_path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Successfully injected the try-except block.")
