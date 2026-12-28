from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
import html
from http.server import BaseHTTPRequestHandler, HTTPServer
import ssl
import subprocess
import sys
import urllib.parse

ssl._create_default_https_context = ssl._create_unverified_context

try:
    import feedparser
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "feedparser"])
    import feedparser

KST = timezone(timedelta(hours=9))


def format_kst_date(pub_date_str):
    if not pub_date_str:
        return ""
    try:
        dt = parsedate_to_datetime(pub_date_str)
        return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return pub_date_str


def get_news_html(query="IT"):
    query = query.strip() or "IT"
    encoded_q = urllib.parse.quote(query)
    rss_url =f"https://news.google.com/rss/search?q={encoded_q}&hl=ko&gl=KR&ceid=KR:ko"
    feed = feedparser.parse(rss_url)
    entries = getattr(feed, "entries", [])
    print(f"[{query}] 불러온 기사 수: {len(entries)}개")

    body = ""
    if entries:
        for entry in entries:
            title = html.escape(entry.title)
            link = entry.link
            source = (
                html.escape(entry.source.title)
                if hasattr(entry, "source") and "title" in entry.source
                else "Google 뉴스"
            )
            raw_date = (
                entry.published if hasattr(entry, "published") else ""
            )
            kst_date = html.escape(format_kst_date(raw_date))
            body += f"""
            <div class="news-card">
                <a class="news-title" href="{link}" target="_blank">{title}</a>
                <div class="news-meta">
                    <span class="source">{source}</span>
                    <span>🕒 {kst_date}</span>
                </div>
            </div>
            """
    else:
        body = f"""
        <div class="news-card" style="border-left: 4px solid #e53935;">
            <p><strong>'{html.escape(query)}'에 대한 기사를 찾지 못했습니다.</strong></p>
        </div>
        """

    safe_query = html.escape(query)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_query} - 뉴스 피드</title>
    <style>
        body {{ font-family: sans-serif; line-height: 1.6; max-width: 800px; margin: 16px auto; padding: 0 16px; background-color: #f4f6f8; color: #222; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #1a73e8; padding-bottom: 10px; margin-bottom: 14px; }}
        h1 {{ color: #1a73e8; font-size: 20px; margin: 0; }}
        .home-btn {{ background-color: #e8f0fe; color: #1a73e8; text-decoration: none; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: bold; }}
        .search-box {{ display: flex; gap: 8px; margin-bottom: 18px; }}
        .search-input {{ flex: 1; padding: 10px 14px; border: 1px solid #ccc; border-radius: 8px; font-size: 15px; outline: none; }}
        .search-btn {{ background-color: #1a73e8; color: #fff; border: none; padding: 0 18px; border-radius: 8px; font-size: 15px; font-weight: bold; }}
        .news-card {{ background: #fff; margin-bottom: 14px; padding: 16px 18px; border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.06); }}
        .news-title {{ text-decoration: none; color: #111; font-size: 16px; font-weight: bold; display: block; margin-bottom: 8px; }}
        .news-meta {{ font-size: 12px; color: #666; display: flex; align-items: center; gap: 8px; }}
        .source {{ font-weight: bold; color: #1a73e8; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📰 {safe_query} 뉴스 피드</h1>
        <a href="/" class="home-btn">🏠 홈(IT)</a>
    </div>
    <form class="search-box" action="/" method="get">
        <input type="text" name="q" class="search-input" value="{safe_query}" placeholder="검색어를 입력하세요">
        <button type="submit" class="search-btn">검색</button>
    </form>
    {body}
</body>
</html>"""


class NewsHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed_path.query)
        query = params.get("q", ["IT"])[0]
        content = get_news_html(query).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *args):
        pass


PORT = 8081
server = HTTPServer(("127.0.0.1", PORT), NewsHandler)
print(f"서버 실행 완료: http://localhost:{PORT}")
try:
    server.serve_forever()
except KeyboardInterrupt:
    server.server_close()
