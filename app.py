"""
科技信息聚合应用 - 主应用入口
"""
import os
import logging
import threading
from flask import Flask, render_template
from extensions import db
from config import DATA_SOURCES, CATEGORY_MAP

# --- 日志 ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# --- 应用 ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", os.urandom(24).hex())
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'tech_aggregator.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# 注册路由前先初始化数据库表
with app.app_context():
    from models import Article, ScrapeLog
    db.create_all()

# Gunicorn 启动时也启动调度器（每个 worker 检查 leader 标记，仅第一个启动）
_scheduler_started = False
_scheduler_lock = threading.Lock()

def _ensure_scheduler():
    global _scheduler_started
    with _scheduler_lock:
        if not _scheduler_started:
            from scheduler import start_scheduler
            threading.Thread(target=lambda: start_scheduler(30), daemon=True).start()
            _scheduler_started = True

# 通过 before_request 延迟启动（兼容 gunicorn 多 worker）
@app.before_request
def _startup_scheduler():
    _ensure_scheduler()

# --- API 路由 ---
@app.route("/api/sources")
def api_sources():
    return [{"id": s["id"], "name": s["name"], "category": s["category"], "type_name": s.get("type_name", ""), "enabled": s.get("enabled", True)} for s in DATA_SOURCES]


@app.route("/api/articles")
def api_articles():
    from flask import request
    from models import Article
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    source_id = request.args.get("source_id", "")
    category = request.args.get("category", "")
    keyword = request.args.get("keyword", "")

    query = Article.query.order_by(Article.id.desc())
    if source_id:
        query = query.filter(Article.source_id == source_id)
    if category:
        query = query.filter(Article.category == category)
    if keyword:
        query = query.filter(Article.title.contains(keyword))

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "articles": [a.to_dict() for a in pagination.items],
        "total": pagination.total,
        "page": page,
        "per_page": per_page,
        "pages": pagination.pages,
    }


@app.route("/api/scrape")
def api_scrape():
    from scraper import scrape_all
    from models import Article, ScrapeLog

    results = scrape_all()
    total_new = 0
    items = []
    for sid, info in results.items():
        status = "success" if info["error"] is None else "fail"
        log = ScrapeLog(
            source_id=sid,
            source_name=info["source"]["name"],
            status=status,
            new_count=info["new_count"],
            error_msg=info.get("error", ""),
        )
        db.session.add(log)
        total_new += info["new_count"]
        items.append({
            "source_id": sid,
            "source_name": info["source"]["name"],
            "status": status,
            "new_count": info["new_count"],
            "error": info.get("error", ""),
        })
    db.session.commit()
    articles = Article.query.order_by(Article.id.desc()).limit(50).all()
    return {"total_new": total_new, "sources": items, "articles": [a.to_dict() for a in articles]}


@app.route("/api/export/<fmt>")
def api_export(fmt):
    from flask import Response
    from models import Article
    import csv, json
    from io import StringIO, BytesIO
    from datetime import datetime

    articles = Article.query.order_by(Article.id.desc()).all()

    if fmt == "csv":
        si = StringIO()
        writer = csv.writer(si)
        writer.writerow(["ID", "标题", "链接", "来源", "类别", "类型", "发布日期", "摘要"])
        for a in articles:
            writer.writerow([a.id, a.title, a.url, a.source_name,
                             CATEGORY_MAP.get(a.category, a.category), a.type_name,
                             a.publish_date, a.summary])
        resp = Response(si.getvalue(), content_type="text/csv; charset=utf-8-sig")
        resp.headers["Content-Disposition"] = f"attachment; filename=articles_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return resp

    elif fmt == "excel":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "科技信息"
        ws.append(["ID", "标题", "链接", "来源", "类别", "类型", "发布日期", "摘要"])
        for a in articles:
            ws.append([a.id, a.title, a.url, a.source_name,
                       CATEGORY_MAP.get(a.category, a.category), a.type_name,
                       a.publish_date, a.summary])
        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        resp = Response(bio.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp.headers["Content-Disposition"] = f"attachment; filename=articles_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return resp

    elif fmt == "json":
        data = [a.to_dict() for a in articles]
        resp = Response(json.dumps(data, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
        resp.headers["Content-Disposition"] = f"attachment; filename=articles_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        return resp

    return {"error": f"不支持的导出格式: {fmt}"}, 400


@app.route("/api/logs")
def api_logs():
    from flask import request
    from models import ScrapeLog
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)
    pagination = ScrapeLog.query.order_by(ScrapeLog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return {"logs": [l.to_dict() for l in pagination.items], "total": pagination.total, "page": page, "pages": pagination.pages}


@app.route("/api/stats")
def api_stats():
    from models import Article
    total = Article.query.count()
    source_stats = db.session.query(Article.source_id, Article.source_name, db.func.count(Article.id)).group_by(Article.source_id, Article.source_name).all()
    cat_stats = db.session.query(Article.category, db.func.count(Article.id)).group_by(Article.category).all()
    return {
        "total": total,
        "by_source": [{"source_id": s[0], "source_name": s[1], "count": s[2]} for s in source_stats],
        "by_category": [{"category": c[0], "label": CATEGORY_MAP.get(c[0], c[0]), "count": c[1]} for c in cat_stats],
    }


@app.route("/api/interval")
def api_get_interval():
    from scheduler import get_current_interval
    return {"interval": get_current_interval()}


@app.route("/api/interval", methods=["POST"])
def api_set_interval():
    from flask import request
    from scheduler import update_interval
    data = request.get_json(force=True)
    minutes = int(data.get("interval", 30))
    update_interval(minutes)
    return {"interval": minutes, "message": "刷新间隔已更新"}


# --- 前端 ---
@app.route("/")
def index():
    return render_template("index.html")


# --- 启动 ---
if __name__ == "__main__":
    from scheduler import start_scheduler
    threading.Thread(target=lambda: start_scheduler(30), daemon=True).start()

    port = int(os.environ.get("PORT", 5000))
    print(f"\n  科技信息聚合应用 已启动")
    print(f"  访问地址: http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)