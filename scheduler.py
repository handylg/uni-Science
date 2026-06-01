"""
科技信息聚合应用 - 定时任务调度模块
"""
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from models import ScrapeLog

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
_current_interval = 30  # 默认 30 分钟
_job_id = "auto_scrape"


def _do_scrape():
    """执行自动抓取并记录日志"""
    from app import app
    from extensions import db
    from scraper import scrape_all

    with app.app_context():
        results = scrape_all()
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
        db.session.commit()
        total_new = sum(info["new_count"] for info in results.values())
        logger.info(
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
            f"自动抓取完成, 新增 {total_new} 条"
        )


def start_scheduler(interval_minutes=30):
    """启动定时任务"""
    global _current_interval

    try:
        if scheduler.get_job(_job_id):
            scheduler.remove_job(_job_id)
    except Exception:
        pass

    _current_interval = interval_minutes
    scheduler.add_job(
        _do_scrape,
        "interval",
        minutes=interval_minutes,
        id=_job_id,
        replace_existing=True,
    )
    if not scheduler.running:
        scheduler.start()
    logger.info(f"定时抓取已启动: 每 {interval_minutes} 分钟")


def update_interval(interval_minutes):
    """更新定时抓取间隔"""
    global _current_interval
    _current_interval = interval_minutes
    try:
        if scheduler.get_job(_job_id):
            scheduler.reschedule_job(_job_id, trigger="interval", minutes=interval_minutes)
        logger.info(f"抓取间隔已更新为 {interval_minutes} 分钟")
    except Exception as e:
        logger.error(f"更新间隔失败: {e}")
        start_scheduler(interval_minutes)


def get_current_interval():
    return _current_interval