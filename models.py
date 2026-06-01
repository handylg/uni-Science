"""
科技信息聚合应用 - 数据模型
"""
from datetime import datetime
from extensions import db


class Article(db.Model):
    """科技文章模型"""

    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(500), nullable=False, index=True)
    url = db.Column(db.String(1000), nullable=False)
    source_id = db.Column(db.String(50), nullable=False, index=True)
    source_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    type_name = db.Column(db.String(100), nullable=False)
    summary = db.Column(db.Text, default="")
    publish_date = db.Column(db.String(50), default="")
    keyword_list = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "url": self.url,
            "source_id": self.source_id,
            "source_name": self.source_name,
            "category": self.category,
            "type_name": self.type_name,
            "summary": self.summary,
            "publish_date": self.publish_date,
            "keyword_list": self.keyword_list,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }

    def __repr__(self):
        return f"<Article {self.id}: {self.title[:50]}>"


class ScrapeLog(db.Model):
    """抓取日志"""

    __tablename__ = "scrape_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    source_id = db.Column(db.String(50), nullable=False)
    source_name = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False)  # success / fail
    new_count = db.Column(db.Integer, default=0)
    error_msg = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "source_id": self.source_id,
            "source_name": self.source_name,
            "status": self.status,
            "new_count": self.new_count,
            "error_msg": self.error_msg,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }