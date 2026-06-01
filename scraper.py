"""
科技信息聚合应用 - 抓取引擎
"""
import re
import logging
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from config import DATA_SOURCES

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

TIMEOUT = 15


def _parse_date(raw_text, source_id=""):
    """尝试从原始文本中提取日期"""
    if not raw_text:
        return ""
    raw_text = raw_text.strip()
    # yyyy-mm-dd
    m = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", raw_text)
    if m:
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
    # mm-dd
    m = re.search(r"(\d{2})[-/](\d{2})", raw_text)
    if m:
        return f"{datetime.now().year}-{m.group(1)}-{m.group(2)}"
    return raw_text[:50]


def scrape_source(source):
    """
    抓取单个数据源

    Returns:
        list: 文章列表，每篇 {title, url, publish_date, summary}
    """
    articles = []
    try:
        resp = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
        resp.encoding = source.get("encoding", "utf-8")
        if resp.status_code != 200:
            logger.warning(f"[{source['id']}] HTTP {resp.status_code}")
            return articles

        soup = BeautifulSoup(resp.text, "lxml")
        selectors = source.get("selectors", {})
        items = soup.select(selectors.get("list", "li"))

        if not items:
            # 降级：尝试通用列表选择器
            items = soup.select("ul li, ol li, div.list li, div.news-list li")
            items = items[:20] if len(items) > 20 else items

        seen = set()
        for item in items:
            link_el = item.select_one(selectors.get("link", "a"))
            if not link_el:
                continue
            title = link_el.get_text(strip=True)
            if not title or len(title) < 4:
                continue
            href = link_el.get("href", "")
            if not href:
                continue
            if href.startswith("/"):
                href = source.get("base_url", "") + href
            elif not href.startswith("http"):
                href = source.get("base_url", "").rstrip("/") + "/" + href.lstrip("/")

            if href in seen:
                continue
            seen.add(href)

            date_el = item.select_one(selectors.get("date", "span"))
            date_text = date_el.get_text(strip=True) if date_el else ""

            articles.append(
                {
                    "title": title,
                    "url": href,
                    "publish_date": _parse_date(date_text, source["id"]),
                    "summary": "",
                }
            )
    except requests.exceptions.Timeout:
        logger.warning(f"[{source['id']}] 请求超时")
    except Exception as e:
        logger.error(f"[{source['id']}] 抓取异常: {e}")

    return articles


def scrape_all():
    """
    抓取所有启用的数据源

    Returns:
        dict: {source_id: {"source": source, "articles": [...], "new_count": int, "error": str or None}}
    """
    from extensions import db
    from models import Article

    results = {}
    for source in DATA_SOURCES:
        if not source.get("enabled", True):
            continue
        sid = source["id"]
        error = None
        new_count = 0
        try:
            articles = scrape_source(source)
            for art in articles:
                existing = Article.query.filter_by(
                    source_id=sid, title=art["title"]
                ).first()
                if existing:
                    continue
                article = Article(
                    title=art["title"],
                    url=art["url"],
                    source_id=sid,
                    source_name=source["name"],
                    category=source.get("category", "news"),
                    type_name=source.get("type_name", "科技信息"),
                    summary=art.get("summary", ""),
                    publish_date=art.get("publish_date", ""),
                )
                db.session.add(article)
                new_count += 1
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            error = str(e)
            logger.error(f"[{sid}] 存储异常: {e}")

        results[sid] = {
            "source": source,
            "articles": articles if not error else [],
            "new_count": new_count,
            "error": error,
        }
    return results