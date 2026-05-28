import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'super_secret_svn_key_123'
    MYSQL_HOST = 'localhost'
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = 'Janish@123'
    MYSQL_DB = 'svn_desktop'
    MYSQL_CURSORCLASS = 'DictCursor'
    SVN_STORAGE_ROOT = os.environ.get('SVN_STORAGE_ROOT') or r'd:\v_labs _imporatant_file\svn\svn_storage'
