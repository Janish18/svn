# main   
import os
import sys
import json
import time
import subprocess
import winreg
import socket
from datetime import datetime

# ---------------- CONFIG ----------------
CONFIG_DIR = os.path.expanduser(
    f"C:\\Users\\{os.getlogin()}\\AppData\\Local\\MyTracker"
)
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

os.makedirs(CONFIG_DIR, exist_ok=True)

# ---------------- INTERNET CHECK ----------------
def wait_for_internet():
    print("🌐 Checking internet connection...")

    while True:
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=15)
            print("✅ Internet connected")
            return True
        except:
            print("⏳ No internet... retrying in 5 seconds")
            time.sleep(5)

# ---------------- ADD TO STARTUP ----------------
def add_to_startup():
    try:
        app_name = "MyTracker"
        exe_path = sys.executable

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            key_path,
            0,
            winreg.KEY_ALL_ACCESS
        )

        try:
            existing_value, _ = winreg.QueryValueEx(key, app_name)
            if existing_value == exe_path:
                return
        except FileNotFoundError:
            pass

        winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, exe_path)
        winreg.CloseKey(key)

        print("✅ Startup added")

    except Exception as e:
        print("❌ Startup Error:", e)

# ---------------- RUN WIZARD ----------------
def run_wizard():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    wizard_path = os.path.join(base_dir, "wizard.py")

    # Launch wizard and check for errors
    try:
        proc = subprocess.Popen([sys.executable, wizard_path])
        print(f"🧩 Wizard launched: PID {proc.pid}")
    except Exception as e:
        print("❌ Failed to launch wizard:", e)
        return

    # Instead of blocking, just return and let the wizard handle saving the config
    print("🧩 Wizard running. Waiting for user to complete setup...")

# ---------------- LOAD CONFIG ----------------
def load_config():
    try:
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    except:
        return {}

# ---------------- MAIN ----------------
if __name__ == "__main__":

    print("🚀 Application Starting...")

    # ⏳ Step 1: System delay
    time.sleep(30)

    # 🌐 Step 2: Wait for internet
    wait_for_internet()

    # 🔁 Step 3: Add to startup
    add_to_startup()

    # 🧩 Step 4: Run wizard if needed
    if not os.path.exists(CONFIG_PATH):
        print("🧩 Opening Wizard...")
        run_wizard()
        print("💡 Continue main app. Config will be loaded after wizard completes.")

    # Load config if exists
    config = load_config()
    device_id = config.get("device_id", "UNKNOWN")
    print("✅ Device ID:", device_id)

    # 🔁 Continuous loop (no logging, no API)
    while True:
        try:
            print(f"RUNNING - Device: {device_id} - Time: {datetime.now()}")
        except Exception as e:
            print("❌ Error:", e)

        time.sleep(30) 







import os
import json
import tkinter as tk
from tkinter import ttk, messagebox
import requests

# ---------------- CONFIG ----------------
CONFIG_DIR = os.path.expanduser(f"C:\\Users\\{os.getlogin()}\\AppData\\Local\\MyTracker")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
os.makedirs(CONFIG_DIR, exist_ok=True)

# ---------------- API CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "MtcEhKULjUQL5rwEjqn0/3Ei8vbnuXFl943dNgkTz4ze+9+lHib/Apwou6xpLyhbHJ8NOElFJ5xANdIQu0BrhKcuhY7PgO4PrpO0UC1CvPw0Tnap2oGPIaOwFQcbH2Un4t51N52fluU2MJqKqsS76s6mzfJ3pdR1jiXXatOFdMPXm7t/kYknWXNjYT11u9lEIXgqmvKVQ8Mp+CmBTe7eA7ZPZAVVSWxuMwyyq9dEQBwuEW1sJ0cmypdG4EwA+2X6nFmHB20PFnwxvROnsSy9sfK882lx4oC86GG2HaYYhSHln4fxYZsXLULCaGo6w+lG5AudojjOEng4e9h8uG1XSA=="  # Replace with actual VMETID

# ---------------- SAVE CONFIG & SEND TO API ----------------
def save_device_id():
    device_id = entry_device.get().strip()
    if not device_id:
        messagebox.showerror("Error", "Please enter Device ID")
        return

    # Save locally
    config = {"device_id": device_id}
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4)

    # Prepare API payload
    payload = {
        "assestId": 1,       # your asset ID or device mapping
        "deviceId": device_id
    }

    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    # Send API request
    try:
        response = requests.post(API_URL, json=payload, headers=headers, timeout=15)
        if response.status_code == 200:
            resp_json = response.json()
            messagebox.showinfo("Success", f"Device ID saved and sent!\nAPI Response: {resp_json}")
        else:
            messagebox.showwarning("API Error", f"Failed to send Device ID.\nStatus: {response.status_code}\nResponse: {response.text}")
    except Exception as e:
        messagebox.showerror("Connection Error", f"Could not connect to API:\n{str(e)}")

    root.destroy()

# ---------------- UI ----------------
root = tk.Tk()
root.title("Device Setup")
root.geometry("400x220")
root.resizable(False, False)

style = ttk.Style(root)
style.theme_use("clam")

frame = ttk.Frame(root, padding=20)
frame.pack(expand=True, fill="both")

style.configure("Card.TFrame", background="#e0f7fa")
frame.configure(style="Card.TFrame")
style.configure("TLabel", background="#e0f7fa", font=("Helvetica", 12))
style.configure("TEntry", font=("Helvetica", 12))
style.configure("TButton", font=("Helvetica", 12, "bold"), padding=6,
                foreground="#ffffff", background="#00796b")
style.map("TButton",
          foreground=[("active", "#13c04c")],
          background=[("active", "#5016f0")])

ttk.Label(frame, text="Device Registration", font=("Helvetica", 16, "bold")).pack(pady=(0, 20))
ttk.Label(frame, text="Enter Device ID:").pack(pady=(0, 5))

entry_device = ttk.Entry(frame, width=30)
entry_device.pack(pady=(0, 20))

ttk.Button(frame, text="Save Device ID", command=save_device_id).pack(pady=(0, 10))

root.mainloop()





import time
import psutil
import threading
import sys
from datetime import datetime
import requests
import json
import win32gui
import win32process

# ---------------- CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "ZNAgRlqrxjxs6fUbMChFPrIH6ivdRlASehZQJrgKrfLIC4iPFO6xDR7TlrvGeayKTkgDV2p494xAQUjcDVPkZreKG+j5wM+TvvhQp+HSCKkYQXuBypVS6z2EZ1V15O9kC5yiA2bXL3rpxwPAweH3hp7HotksxPVt7/b2oQ8JkFKLOjCvnBdcBjWDxc3Bqr2nTY1F2lv51IWjccDHPydUmIvGRZfiCC9QvQO3xoIYh5hxD4EMRVtuY8EluK2BY6Yd4+3A0W6jK2nOOfv/TGw20tTezowXDN140WbEdzSzFxcdTE9GfvxVvnKk4TUxBT59+qMFOR4AqOECksgvKxjMcw=="

IGNORE_TITLES = [
    "", "Unknown Application", "Run", "Open", "Save As", "Save",
    "Select", "Browse", "File Upload", "File Download", "Open Folder",
    "Program Manager", "UnlockingWindow", "Windows Default Lock Screen",
    "Start", "Search"
]

running = True
last_window = None
window_start_time = datetime.now()

# ---------------- HELPER FUNCTIONS ----------------
def get_active_app_name():
    """Return the active window's title and process name"""
    try:
        hwnd = win32gui.GetForegroundWindow()
        title = win32gui.GetWindowText(hwnd).strip()
        if title and title not in IGNORE_TITLES and len(title) >= 3:
            # Get process name
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            return f"{title} ({proc.name()})"
        else:
            # fallback to process name only
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            return proc.name()
    except Exception as e:
        return "Unknown"

def call_rest_post(api_url, payload, headers):
    """Send JSON payload to Java API"""
    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=15)
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"API Error {response.status_code}", "response": response.text}
    except Exception as e:
        return {"error": str(e)}

def format_duration(duration):
    """Format timedelta as HH:MM:SS.mmm"""
    total_seconds = int(duration.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    milliseconds = int(duration.microseconds / 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"

def log_application_usage(app_name, start, end):
    """Send application usage data to API"""
    duration = end - start
    payload = app_name
    headers = {
        "Content-Type": "application/json",
        "VMETID": "ZNAgRlqrxjxs6fUbMChFPrIH6ivdRlASehZQJrgKrfLIC4iPFO6xDR7TlrvGeayKTkgDV2p494xAQUjcDVPkZreKG+j5wM+TvvhQp+HSCKkYQXuBypVS6z2EZ1V15O9kC5yiA2bXL3rpxwPAweH3hp7HotksxPVt7/b2oQ8JkFKLOjCvnBdcBjWDxc3Bqr2nTY1F2lv51IWjccDHPydUmIvGRZfiCC9QvQO3xoIYh5hxD4EMRVtuY8EluK2BY6Yd4+3A0W6jK2nOOfv/TGw20tTezowXDN140WbEdzSzFxcdTE9GfvxVvnKk4TUxBT59+qMFOR4AqOECksgvKxjMcw=="
    }
    resp = call_rest_post(API_URL, payload, headers)
    print(json.dumps(resp, indent=2))

# ---------------- MONITOR APPLICATION USAGE ----------------
def monitor_applications():
    global last_window, window_start_time
    while running:
        app_name = get_active_app_name()
        now = datetime.now()
        if last_window != app_name:
            if last_window:
                log_application_usage(last_window, window_start_time, now)
            last_window = app_name
            window_start_time = now
        time.sleep(1)

# ---------------- MAIN ----------------
if __name__ == "__main__":
    threading.Thread(target=monitor_applications, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        running = False
        if last_window:
            log_application_usage(last_window, window_start_time, datetime.now())
        sys.exit()              
        
        
        
        
        
        
        
# download        # 
import os
import sqlite3
import shutil
import requests
import time
from datetime import datetime, timedelta
import json

# ---------------- CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "QcMBLEj4VUjepEyxo9Rfs750KfuZiBOnHzj+ZWikcntlufJRgWrAdvREmY1onRKj8KyIHUvNsjuQAnsQES29eMU721I406w0BGp5tXRjhUVKXFHPtrL4nM/OPmdqxBFtun0jjD2Qw7sH335xrqEen45jKkqkiYOjRSgylN8EWV4QsPJeqd/KUg3XC2prmonN8vQ8vbNC13Da/6Jz2az+6Py+kmMsgxX/F5NynDuvMEgbwYQd5n4ecmh3qzPfXU3S9qjrxyhgrdMhk/afLurJx6k9yNzNs6aI1UgAdXjmnEZWu0CDg7uHLptJhfifC5mDpbqjPpQEPf6PHFk5wuvvWg=="


last_download_time = 0

# ---------------- TIME CONVERSION ----------------
def chrome_time(t):
    return datetime(1601, 1, 1) + timedelta(microseconds=t)

def firefox_time(t):
    return datetime(1970, 1, 1) + timedelta(microseconds=t)

# ---------------- GET CHROME / EDGE PATHS ----------------
def get_chromium_profiles(base_path):
    profiles = []
    if not os.path.exists(base_path):
        return profiles

    for folder in os.listdir(base_path):
        if folder == "Default" or folder.startswith("Profile"):
            history = os.path.join(base_path, folder, "History")
            if os.path.exists(history):
                profiles.append(history)
    return profiles

# ---------------- GET FIREFOX PATHS ----------------
def get_firefox_profiles():
    profiles = []
    base = os.path.join(os.path.expanduser("~"),
                        r"AppData\Roaming\Mozilla\Firefox\Profiles")

    if not os.path.exists(base):
        return profiles

    for folder in os.listdir(base):
        db = os.path.join(base, folder, "places.sqlite")
        if os.path.exists(db):
            profiles.append(db)

    return profiles

# ---------------- GET DOWNLOADS ----------------
def get_new_downloads():
    global last_download_time
    new_data = []

    # -------- CHROME --------
    chrome_base = os.path.join(os.path.expanduser("~"),
                               r"AppData\Local\Google\Chrome\User Data")
    for db in get_chromium_profiles(chrome_base):
        new_data += read_chromium(db, "Chrome")

    # -------- EDGE --------
    edge_base = os.path.join(os.path.expanduser("~"),
                             r"AppData\Local\Microsoft\Edge\User Data")
    for db in get_chromium_profiles(edge_base):
        new_data += read_chromium(db, "Edge")

    # -------- FIREFOX --------
    for db in get_firefox_profiles():
        new_data += read_firefox(db)

    return new_data

# ---------------- READ CHROMIUM ----------------
def read_chromium(db_path, browser):
    TEMP_DB = f"temp_{browser}.db"
    global last_download_time
    data = []

    temp_db = f"temp_{browser}.db"   # ✅ FIXED

    try:
        shutil.copy2(db_path, temp_db)
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT target_path, tab_url, start_time
            FROM downloads
            ORDER BY start_time DESC
        """)

        for path, url, start_time in cursor.fetchall():

            if start_time <= last_download_time:
                continue   # ✅ FIXED (NOT break)

            if not path:
                continue

            dt = chrome_time(start_time)

            record = {
                "browser": browser,
                "fileName": os.path.basename(path),
                "filePath": path,
                "source": url if url else "Unknown",
                "date": dt.strftime("%Y-%m-%d"),
                "time": dt.strftime("%H:%M:%S")
            }

            data.append(record)

            if start_time > last_download_time:
                last_download_time = start_time

        conn.close()

    except Exception as e:
        print(f"❌ {browser} Error:", e)

    return data

# ---------------- READ FIREFOX ----------------
def read_firefox(db_path):
    temp_db = "temp_firefox.db"      # inside read_firefox()
    global last_download_time
    data = []

    try:
        shutil.copy2(db_path, temp_db)
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT content, dateAdded
            FROM moz_annos
            WHERE content LIKE 'file%'
            ORDER BY dateAdded DESC
        """)

        for path, t in cursor.fetchall():

            if t <= last_download_time:
                break

            file_path = path.replace("file:///", "")
            dt = firefox_time(t)

            record = {
                "browser": "Firefox",
                "fileName": os.path.basename(file_path),
                "filePath": file_path,
                "source": "Unknown",
                "date": dt.strftime("%Y-%m-%d"),
                "time": dt.strftime("%H:%M:%S")
            }

            data.append(record)

            if t > last_download_time:
                last_download_time = t

        conn.close()

    except Exception as e:
        print("❌ Firefox Error:", e)

    return data

# ---------------- SEND TO API ----------------
def send_to_api(data):
    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    payload = data

    print("\n📦 SENDING JSON:")
    print(json.dumps(payload, indent=2))

    try:
        response = requests.post(API_URL, json=payload, headers=headers, timeout=10)
        print("📡 STATUS:", response.status_code)

        try:
            resp_json = response.json()
            print("📡 RESPONSE:", resp_json)

            # ✅ Adjusted check: treat 'Success' message or status 200 as success
            if resp_json.get("message") == "Success" or resp_json.get("status") == "200":
                print(f"✅ DB SUCCESS: {data['fileName']}")
            else:
                print("⚠️ DB RESPONSE NOT SUCCESS:", resp_json)

        except Exception as e:
            print("⚠️ Non-JSON response:", response.text, "|", e)

    except Exception as e:
        print("❌ CONNECTION ERROR:", e)
# ---------------- INIT ----------------
def initialize():
    global last_download_time

    print("🔄 Initializing... (ignoring old downloads)")

    all_downloads = get_new_downloads()

    # Set last_download_time to latest
    if all_downloads:
        last_download_time = max([
            int(datetime.strptime(d["date"] + " " + d["time"], "%Y-%m-%d %H:%M:%S").timestamp()*1000000)
            for d in all_downloads
        ])

    print("✅ Ready for NEW downloads")

# ---------------- MAIN LOOP ----------------
def track():
    initialize()

    print("🚀 Live Tracking Started (Chrome + Edge + Firefox)")

    while True:
        new_items = get_new_downloads()
        print("🔍 FOUND DOWNLOADS:", len(new_items))

        for item in new_items:
            send_to_api(item)

        time.sleep(60)

# ---------------- RUN ----------------
if __name__ == "__main__":
    track()          
    
    
    
    
    
    
    
    
# install app 
import winreg
import requests
from datetime import datetime
import json
import time

API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "ZkmrDg9GI69yXyPGCEi+KkTBYJtQVvsHXgcDIKgfqZOVOO41DwCaHp4YY+lMehrrsciL1Xa0NW+Ei5kWepITvuV5AU7A/STKVoI1/RGnsujt9Vuy/gOe13Fp/jOP0Ak3SjHFsrto7QzIYr66vs84/5E4w6NR700Fx7hcq0dkEVufz29JtT2Nv6qGBmH5ZeSGqNKP4UylArenRGrTb4xGkKPm5lntdBXNqsdwd441JEPm+C3EHUnKtk0KIdZS1vzBIyMWZNVEknAMppGFGKwrxf9TRes95H899xsll8PHyoeI7TWYi5YX6HBa6p5pWBA6jELd2M952hgKOnGp0bqPJw=="


# ---------------- GET INSTALLED APPS ----------------
def get_installed_apps():
    apps = []
    today_dt = datetime.now()
    today_str = today_dt.strftime("%d-%m-%Y")  # ✅ human-readable format

    reg_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    ]

    for path in reg_paths:
        try:
            reg = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
        except:
            continue

        for i in range(winreg.QueryInfoKey(reg)[0]):
            try:
                subkey_name = winreg.EnumKey(reg, i)
                subkey = winreg.OpenKey(reg, subkey_name)

                name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                if not name:
                    continue

                version = "Unknown"
                installed_date = None

                try:
                    version = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                except:
                    pass

                try:
                    install_raw = winreg.QueryValueEx(subkey, "InstallDate")[0]
                    install_dt = datetime.strptime(str(install_raw), "%Y%m%d")
                    installed_date = install_dt.strftime("%d-%m-%Y")  # ✅ DD-MM-YYYY
                except:
                    installed_date = None

                if install_dt and install_dt.date() == today_dt.date():
                    status_id = 1
                    status_name = "Update"
                else:
                    status_id = 2
                    status_name = "Not Update"

                apps.append({
                    "applicationName": name,
                    "version": version,
                    "installedDate": installed_date,
                    "lastUpdate": today_str,
                    "installedAppStatusId": status_id,
                    "installedAppStatus": status_name,
                    "configurationId": 0

                })

            except:
                continue

    return apps


# ---------------- API CALL ----------------
def send_one_by_one(apps):
    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    for app in apps:
        payload = app   # ✅ single object

        print("\n📦 SENDING:")
        print(json.dumps(payload, indent=2))

        try:
            response = requests.post(API_URL, json=payload, headers=headers, timeout=10)
            try:
                resp_json = response.json()
                print("📡 RESPONSE JSON:", json.dumps(resp_json, indent=2))
            except:
                print("📡 RESPONSE TEXT:", response.text)
        except Exception as e:
            print("❌ ERROR:", str(e))

        time.sleep(0.5)  # avoid API overload


# ---------------- MAIN ----------------
if __name__ == "__main__":
    apps = get_installed_apps()
    send_one_by_one(apps)       
    
    
    
    
    
    
    
    
# install app update  
import winreg
import requests
from datetime import datetime
import json
import time
import threading

API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "PnbAgyW7mjAV918UCHzmH8gMD7uqzNZ/UDsyIQ6KvZhqFHSbjtpU/z/8Pi1Miaj1Kq+cN4tpW8r+vZYyXWUrAF8cObLU8ckvKuxwiglMAjaot6c24CUD0RKH9e013sTcU+hr5BzfG0IHNjGJ/wU05vu4XyXb1U8qYFmTtyYx4gnKw9RgRxisHvSaWa2rdf5U8JcnR/3lwVltJ8XOY9hY4rKnR7SWsZ80YwCUVjs82IbXciU7jdpIFgzzR7om5SUD7Btj1jgBPuXJNQALP4IaGthN44y1KpBQhQSRBuqR3wGCGAafMjNxwdU7HlDAD5FhRkQqvOAo9V4a98B6Yf38Mw=="

POLL_INTERVAL = 10  # seconds


# ---------------- GET INSTALLED APPS ----------------
def get_installed_apps():
    apps = {}
    reg_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    ]

    for path in reg_paths:
        try:
            reg = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
        except:
            continue

        for i in range(winreg.QueryInfoKey(reg)[0]):
            try:
                subkey_name = winreg.EnumKey(reg, i)
                subkey = winreg.OpenKey(reg, subkey_name)

                name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                if not name:
                    continue

                version = "Unknown"
                install_date = None

                try:
                    version = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                except:
                    pass

                try:
                    install_raw = winreg.QueryValueEx(subkey, "InstallDate")[0]
                    install_date = datetime.strptime(str(install_raw), "%d-%m-%Y").strftime("%d-%m-%Y")
                except:
                    pass

                apps[name] = {
                    "applicationName": name,
                    "version": version,
                    "installedDate": install_date
                }

            except:
                continue

    return apps


# ---------------- SEND TO API ----------------
# ---------------- SEND TO API ----------------
def send_to_api(app, status):
    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    # ✅ Status mapping (important for DB)
    status_map = {
        "New Installation": 1,
        "Update": 2,
        "Uninstall": 3,
        "Not Update": 4
    }

    payload = {
        "installedAppsId": 1,
        "applicationName": app.get("applicationName"),
        "version": app.get("version"),
        "installedDate": app.get("installedDate") or "",
        "lastUpdate": datetime.now().strftime("%d-%m-%Y"),
        "installedappStatusId": status_map.get(status, 0),
        "installedappStatus": status,
        "status": 1
    }

    print("\n📦 SENDING:")
    print(json.dumps(payload, indent=2))

    try:
        response = requests.post(API_URL, json=payload, headers=headers, timeout=10)
        print("📡 RESPONSE:", response.status_code, response.text)
    except Exception as e:
        print("❌ ERROR:", str(e))

# ---------------- TRACK APP CHANGES ----------------
def track_installed_apps():
    print("🚀 Starting Installed App Tracker...")
    previous_apps = get_installed_apps()

    # Send initial apps as "Not Update"
    for app in previous_apps.values():
        send_to_api(app, "Not Update")

    while True:
        time.sleep(POLL_INTERVAL)
        current_apps = get_installed_apps()

        # Detect new installations and updates
        for name, app in current_apps.items():
            if name not in previous_apps:
                send_to_api(app, "New Installation")
            elif app["version"] != previous_apps[name]["version"]:
                send_to_api(app, "Update")
            else:
                send_to_api(app, "Not Update")

        # Detect uninstalled apps
        for name, app in previous_apps.items():
            if name not in current_apps:
                send_to_api(app, "Uninstall")

        previous_apps = current_apps


# ---------------- RUN TRACKER ----------------
if __name__ == "__main__":
    tracker_thread = threading.Thread(target=track_installed_apps, daemon=True)
    tracker_thread.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("🛑 Tracker stopped by user.")   
        
        
        
        
        
        
        

        
        
        
        
        
        
# send history
import os
import time
import requests
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ---------------- CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "JPkT7uSuvIZdsTEzM+Y6Xhj+gPr503AJRRJdslykcxAVzhW2Woutzly6p/B6GQ+G8ZaoeKkKrknYNv75aFOhabF74KXU4g06vfFICPJnJs/29FhF7fXXeH3oIzG/4mKZ1WL0V2YKR1mUr8EVsicDw8v2ljxHY+Znxaqv7YyQC28CPsDRh+8wz90Unlag2Bc1Ytc+Iyr4sqkE1pjFUDcnE9zMGsBwdrUrHb+GdoWbQMzbWu6UfJcWvu4wSKJCAg+wdYBC9V1qNMRzQ48+wSYRu17gQk/ATk6fUS/2Xy33EqqKlItymW09PhnHIvP2bpaEEO9W04bAMKchfQYTS8QCZA=="

USER = os.path.expanduser("~")

# 👉 Folders to monitor (SEND ACTION)
SEND_FOLDERS = [
    os.path.join(USER, "Desktop"),
    os.path.join(USER, "Documents"),
    os.path.join(USER, "Downloads"),
    os.path.join(USER, "Pictures"),
    os.path.join(USER, "Videos")
]

# Remove invalid paths
SEND_FOLDERS = [f for f in SEND_FOLDERS if os.path.exists(f)]

# ---------------- API FUNCTION ----------------
def send_to_api(file_path, action):
    payload = {
            "fileName": os.path.basename(file_path),
            "filePath": file_path,
            "destination": action,    
        }

    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    try:
        res = requests.post(API_URL, json=payload, headers=headers, timeout=10)

        if res.status_code == 200:
            print(f"✅ SENT: {os.path.basename(file_path)} ({action})")
        else:
            print(f"❌ API ERROR {res.status_code}: {res.text}")

    except Exception as e:
        print("❌ CONNECTION ERROR:", e)

# ---------------- FILE READY CHECK ----------------
def wait_for_file(file_path, timeout=20):
    start = time.time()
    last_size = -1

    while time.time() - start < timeout:
        if not os.path.exists(file_path):
            time.sleep(0.5)
            continue

        try:
            size = os.path.getsize(file_path)
            if size > 0 and size == last_size:
                return True
            last_size = size
        except:
            pass

        time.sleep(0.5)

    return False

# ---------------- HANDLER ----------------
class SendHandler(FileSystemEventHandler):
    def __init__(self):
        self.processed = set()

    def handle_event(self, file_path, action):
        if file_path.endswith((".tmp", ".crdownload", ".partial")):
            return

        # avoid duplicate
        key = file_path + action
        if key in self.processed:
            return

        # wait until file fully written
        if not wait_for_file(file_path):
            return

        self.processed.add(key)

        send_to_api(file_path, action)

    def on_created(self, event):
        if not event.is_directory:
            self.handle_event(event.src_path, "CREATED")

    def on_moved(self, event):
        if not event.is_directory:
            self.handle_event(event.dest_path, "MOVED")

# ---------------- MONITOR ----------------
def start_send_monitor():
    observer = Observer()

    handler = SendHandler()

    for folder in SEND_FOLDERS:
        observer.schedule(handler, folder, recursive=True)

    observer.start()

    print("🚀 Send History Monitoring Started...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()

    observer.join()

# ---------------- MAIN ----------------
if __name__ == "__main__":
    start_send_monitor() 
    
    
    
    
    
    
    
# system configure
import platform
import getpass
import psutil
import subprocess
from datetime import datetime
import json
import requests

# ---------------- SYSTEM CONFIGURATION ----------------
def system_configuration():
    os_name = platform.system()
    os_version = platform.version()
    machine = platform.machine()
    processor = platform.processor()
    user = getpass.getuser()

    ram = psutil.virtual_memory()
    disk = psutil.disk_usage('C:\\')

    ram_total = round(ram.total / (1024**3), 2)
    ram_used = round(ram.used / (1024**3), 2)
    disk_total = round(disk.total / (1024**3), 2)
    disk_used = round(disk.used / (1024**3), 2)

    # OS INSTALL DATE
    try:
        cmd = [
            "powershell",
            "-Command",
            "(Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion').InstallDate"
        ]
        output = subprocess.check_output(cmd, text=True).strip()
        install_date = datetime.fromtimestamp(int(output)).strftime("%d-%m-%Y")
    except:
        install_date = datetime.now().strftime("%d-%m-%Y")  # fallback

    # WIFI
    wifi_name = "Not Connected"
    try:
        cmd = ["netsh", "wlan", "show", "interfaces"]
        output = subprocess.check_output(cmd, text=True)
        for line in output.splitlines():
            if "SSID" in line and "BSSID" not in line:
                wifi_name = line.split(":")[1].strip()
    except:
        pass

    # BLUETOOTH
    bluetooth_device = "Not Connected"
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class Bluetooth | Where-Object {$_.Status -eq 'OK'} | Select-Object -ExpandProperty FriendlyName"]
        output = subprocess.check_output(cmd, text=True).strip()
        if output:
            bluetooth_device = output.splitlines()[0]
    except:
        pass

    # USB
    usb_device = "Not Connected"
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class USB | Where-Object {$_.Status -eq 'OK'} | Select-Object -ExpandProperty FriendlyName"]
        output = subprocess.check_output(cmd, text=True)
        for line in output.splitlines():
            name = line.strip()
            if name and ("USB" in name or "Mass Storage" in name or "Disk" in name):
                usb_device = name
                break
    except:
        pass

    return {
        "userName": user,
        "osName": os_name,
        "osVersion": os_version,
        "osInstalldate": install_date,
        "machine": machine,
        "processor": processor,
        "ramTotal": str(ram_total),
        "ramUsed": str(ram_used),
        "diskTotal": str(disk_total),
        "diskUsed": str(disk_used),
        "wifiConnected": wifi_name,
        "bluetoothDevice": bluetooth_device,
        "usbDevice": usb_device
    }

# ---------------- REST POST HELPER ----------------
def call_rest_post(url, payload=None, headers=None):
    try:
        response = requests.post(url, json=payload, headers=headers or {'Content-Type': 'application/json'}, timeout=15)
        try:
            return response.json()
        except ValueError:
            return {"error": "Response not JSON", "content": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}

# ---------------- SEND SYSTEM INFO TO JAVA API ----------------
def send_system_info(vmet_id, api_url):
    config = system_configuration()

    # Prepare payload exactly as expected by Java API
    payload =  config
    

    headers = {
        "Content-Type": "application/json",
        "VMETID": "ZN9uO2nMjAo1bY3CdNO0VqhHCrrJh5CwIK4TfABo5mt6MMHZ9OCGMWHw595kRxB/5cx+KuHmgd4aPsYZD+lyyKgJm2TeC3hEASV8zidfsZXYjS8WM8zGTGDhXfd8XbcBpklvfj+W5ml2xPHlsbnVwW8ANcHufSNgEPzoD0eP4DYJyOZPXS/63YHAijuf4pzvTIBIXN8Kwn5eNsgASlYXYIsjY/TtyFTQm1lwOSHjNqvZeUGUK1ZgmuYg6SjUHOZ2TIb3TEOK5p0QIn+d+Vho0LTQcywkf3HWF4M/edpKPBNaU7ssFAhun5HJECysBTMuOw7Rf1wXvt3TaMHTiMcsHw=="

    }

    print("\n📦 JSON SENT TO SERVER:")
    print(json.dumps(payload, indent=2))

    resp = call_rest_post(api_url, payload, headers)

    print("\n📡 API RESPONSE:")
    print(json.dumps(resp, indent=2))
    return resp

# ---------------- MAIN ----------------
if __name__ == "__main__":
    vmet_id = "ZN9uO2nMjAo1bY3CdNO0VqhHCrrJh5CwIK4TfABo5mt6MMHZ9OCGMWHw595kRxB/5cx+KuHmgd4aPsYZD+lyyKgJm2TeC3hEASV8zidfsZXYjS8WM8zGTGDhXfd8XbcBpklvfj+W5ml2xPHlsbnVwW8ANcHufSNgEPzoD0eP4DYJyOZPXS/63YHAijuf4pzvTIBIXN8Kwn5eNsgASlYXYIsjY/TtyFTQm1lwOSHjNqvZeUGUK1ZgmuYg6SjUHOZ2TIb3TEOK5p0QIn+d+Vho0LTQcywkf3HWF4M/edpKPBNaU7ssFAhun5HJECysBTMuOw7Rf1wXvt3TaMHTiMcsHw=="

    api_url = "https://devvgate.vframework.in/vgateapi/processRequest"  # Java API endpoint

    send_system_info(vmet_id, api_url) 
    
    
    
    
    
    
    
    
    
    
    
    
    
# system configure update    
import platform
import getpass
import psutil
import subprocess
from datetime import datetime
import json
import requests

# ---------------- SYSTEM CONFIGURATION ----------------
def system_configuration():
    os_name = platform.system()
    os_version = platform.version()
    machine = platform.machine()
    processor = platform.processor()
    user = getpass.getuser()

    ram = psutil.virtual_memory()
    disk = psutil.disk_usage('C:\\')

    ram_total = str(round(ram.total / (1024**3), 2))
    ram_used = str(round(ram.used / (1024**3), 2))
    disk_total = str(round(disk.total / (1024**3), 2))
    disk_used = str(round(disk.used / (1024**3), 2))

    # OS INSTALL DATE (dd-MM-yyyy as per your Java)
    try:
        cmd = [
            "powershell",
            "-Command",
            "(Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion').InstallDate"
        ]
        output = subprocess.check_output(cmd, text=True).strip()
        install_date = datetime.fromtimestamp(int(output)).strftime("%d-%m-%Y")
    except:
        install_date = datetime.now().strftime("%d-%m-%Y")

    # WIFI
    wifi_name = "Not Connected"
    try:
        cmd = ["netsh", "wlan", "show", "interfaces"]
        output = subprocess.check_output(cmd, text=True)
        for line in output.splitlines():
            if "SSID" in line and "BSSID" not in line:
                wifi_name = line.split(":")[1].strip()
    except:
        pass

    # BLUETOOTH
    bluetooth_device = "Not Connected"
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class Bluetooth | Where-Object {$_.Status -eq 'OK'} | Select-Object -ExpandProperty FriendlyName"]
        output = subprocess.check_output(cmd, text=True).strip()
        if output:
            bluetooth_device = output.splitlines()[0]
    except:
        pass

    # USB
    usb_device = "Not Connected"
    try:
        cmd = ["powershell", "-Command",
               "Get-PnpDevice -Class USB | Where-Object {$_.Status -eq 'OK'} | Select-Object -ExpandProperty FriendlyName"]
        output = subprocess.check_output(cmd, text=True)
        for line in output.splitlines():
            name = line.strip()
            if name and ("USB" in name or "Mass Storage" in name or "Disk" in name):
                usb_device = name
                break
    except:
        pass

    return {
        "configurationId": 2,
        "userName": user,
        "osName": os_name,
        "osVersion": os_version,
        "osInstalldate": install_date,
        "machine": machine,
        "processor": processor,
        "ramTotal": ram_total,
        "ramUsed": ram_used,
        "diskTotal": disk_total,
        "diskUsed": disk_used,
        "wifiConnected": wifi_name,
        "bluetoothDevice": bluetooth_device,
        "usbDevice": usb_device
        
    }

# ---------------- REST POST HELPER ----------------
def call_rest_post(url, payload=None, headers=None):
    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers or {'Content-Type': 'application/json'},
            timeout=15
        )
        try:
            return response.json()
        except ValueError:
            return {"error": "Response not JSON", "content": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}

# ---------------- UPDATE SYSTEM INFO ----------------
def update_system_info(configuration_id, vmet_id, api_url):
    config = system_configuration()

    # ✅ REQUIRED FIELD
    config["status"] = 1
    
    payload =  config

    headers = {
        "Content-Type": "application/json",
        "VMETID": "FXXznFhCKHFsviuzHD0aQbEHbTP3WiF8bCgdvVLBgvFxQAYO+85K59XhoNiz6nVhx993i9C7kwMD3AlXI6DkiR46AtEChvTb1/FTis9qxMYR+WnMTSTs4ZqAyaJ+QVHCtD7xIn+795a53Q80/Y80q4nqX/bbK83MkZMlbGG6467YWRU1QUHVq3BlfJQMD5QBcfbedurxEJPQv94bh5qPqUEjUxtzPl7njgdLYJI+qWZwAH+PUmj/1fl9fdrQsY1A4SBztaiie4R4lNGq5Do7msqeRO0lcYME74jZabb6Ix7SveORg0ocg4+nDPw2GvodZrvA2aTJW+w+xqbCp9KoLg=="

    }

    print("\n📦 FINAL JSON:")
    print(json.dumps(payload, indent=2))

    resp = call_rest_post(api_url, payload, headers)

    print("\n📡 RESPONSE:")
    print(json.dumps(resp, indent=2))

# ---------------- MAIN ----------------
if __name__ == "__main__":
    vmet_id = "FXXznFhCKHFsviuzHD0aQbEHbTP3WiF8bCgdvVLBgvFxQAYO+85K59XhoNiz6nVhx993i9C7kwMD3AlXI6DkiR46AtEChvTb1/FTis9qxMYR+WnMTSTs4ZqAyaJ+QVHCtD7xIn+795a53Q80/Y80q4nqX/bbK83MkZMlbGG6467YWRU1QUHVq3BlfJQMD5QBcfbedurxEJPQv94bh5qPqUEjUxtzPl7njgdLYJI+qWZwAH+PUmj/1fl9fdrQsY1A4SBztaiie4R4lNGq5Do7msqeRO0lcYME74jZabb6Ix7SveORg0ocg4+nDPw2GvodZrvA2aTJW+w+xqbCp9KoLg=="

    api_url = "https://devvgate.vframework.in/vgateapi/processRequest"

    # 🔥 IMPORTANT: use existing ID from DB / create response
    configuration_id = 2

    update_system_info(configuration_id, vmet_id, api_url)  
    
    
    
    
    
    
    
    
    
    
# idle    
import time
import ctypes
import threading
import requests
from datetime import datetime

# ---------------- CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "Nx7pbxEzlEFq9ERfroHekkxv5EfB5VHkSf99TY+dmyl0Vd1HxIqzcH5PXMkSrIXeNz7DzsxBP+gNVNIcFvNZsYi9jS8zAFHklyWuz58JtJR56FzJR6/EVMow7kfX4VRdSo7a/MoqHL5d/PdSeumEYK22mPceLsa+RF65B/66zOZV8e+Qb8+64xAbwqVVNcRU1EPl6QlQmHIfIKfiSsLvJFnskby4ysoaTUW4wNbK67QmDLoYFPVVuLn2pUEvzj7YioQr4YH77RZQ4dkMA/3dac+O59XpcoimXHOQJKyoTSuR4OOarpKWxrC9w/Ic+O9pLKZbYGiVHyq7wDrimvP4cA=="

IDLE_THRESHOLD = 60  # seconds (1 min)

# ---------------- GET IDLE TIME ----------------
class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

def get_idle_duration():
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
    millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
    return millis / 1000.0

# ---------------- API SEND ----------------
def send_to_api(status, start_time, end_time=None):
    payload =status

    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    try:
        res = requests.post(API_URL, json=payload, headers=headers, timeout=10)

        if res.status_code == 200:
            print(f"✅ API SENT: {status}")
        else:
            print(f"❌ API ERROR: {res.status_code} {res.text}")

    except Exception as e:
        print("❌ CONNECTION ERROR:", e)

# ---------------- IDLE MONITOR ----------------
def monitor_idle():
    last_status = None
    idle_start = None

    print("🚀 Idle monitoring started...")

    while True:
        idle_time = get_idle_duration()
        now = datetime.now()

        # ---------------- IDLE ON ----------------
        if idle_time >= IDLE_THRESHOLD and last_status != "IDLE ON":
            last_status = "IDLE ON"
            idle_start = now

            print("🟡 IDLE ON")
            send_to_api("IDLE ON", idle_start)

        # ---------------- IDLE OFF ----------------
        elif idle_time < IDLE_THRESHOLD and last_status == "IDLE ON":
            last_status = "IDLE OFF"

            print("🟢 IDLE OFF")
            send_to_api("IDLE OFF", idle_start, now)

            idle_start = None

        time.sleep(5)

# ---------------- MAIN ----------------
if __name__ == "__main__":
    monitor_idle() 
    
    
    
    
    
    
    
# system status   
import win32gui
import win32con
import threading
import requests
import time
from datetime import datetime

# ---------------- CONFIG ----------------
API_URL = "https://devvgate.vframework.in/vgateapi/processRequest"
VMET_ID = "YOUR_VMET_ID"

last_status = None

# ---------------- SEND TO API ----------------
def send_to_api(status):
    global last_status

    # جلوگیری duplicate
    if status == last_status:
        return

    last_status = status

    payload = status

    headers = {
        "Content-Type": "application/json",
        "VMETID": VMET_ID
    }

    try:
        res = requests.post(API_URL, json=payload, headers=headers, timeout=10)

        if res.status_code == 200:
            print(f"✅ SENT: {status}")
        else:
            print(f"❌ API ERROR {res.status_code}: {res.text}")

    except Exception as e:
        print("❌ CONNECTION ERROR:", e)

# ---------------- WINDOWS EVENT HANDLER ----------------
class SystemMonitor:
    def __init__(self):
        wc = win32gui.WNDCLASS()
        wc.lpszClassName = "SystemMonitor"
        wc.lpfnWndProc = self.wnd_proc

        self.classAtom = win32gui.RegisterClass(wc)

        self.hwnd = win32gui.CreateWindowEx(
            0,
            self.classAtom,
            "SystemMonitor",
            0,
            0, 0, 0, 0,
            0, 0, 0, None
        )

    def wnd_proc(self, hwnd, msg, wparam, lparam):

        # ---------------- SHUTDOWN ----------------
        if msg in (win32con.WM_QUERYENDSESSION, win32con.WM_ENDSESSION):
            send_to_api("PC SHUTDOWN / RESTART")
            return 1

        # ---------------- SLEEP / RESUME ----------------
        elif msg == win32con.WM_POWERBROADCAST:
            if wparam == win32con.PBT_APMSUSPEND:
                send_to_api("PC SLEEP")

            elif wparam in (
                win32con.PBT_APMRESUMESUSPEND,
                win32con.PBT_APMRESUMEAUTOMATIC
            ):
                send_to_api("PC RESUME")

            return 1

        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

# ---------------- START MONITOR ----------------
def start_system_monitor():
    def run():
        try:
            # PC ON event
            send_to_api("PC ON")

            monitor = SystemMonitor()
            win32gui.PumpMessages()

        except Exception as e:
            print("❌ Monitor Error:", e)

    threading.Thread(target=run, daemon=True).start()

# ---------------- MAIN ----------------
if __name__ == "__main__":
    print("🚀 System Status Monitoring Started...")

    start_system_monitor()

    # keep running
    while True:
        time.sleep(1) 







