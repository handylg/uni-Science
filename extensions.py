"""数据库扩展（独立模块，避免循环导入）"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()