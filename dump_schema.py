import pymysql

db = pymysql.connect(host="localhost", user="root", password="Janish@123", db="svn_desktop")
cursor = db.cursor()
cursor.execute("SHOW TABLES")
tables = [t[0] for t in cursor.fetchall()]

for table in tables:
    print(f"\nTable: {table}")
    cursor.execute(f"DESCRIBE {table}")
    columns = cursor.fetchall()
    for col in columns:
        print(col)
