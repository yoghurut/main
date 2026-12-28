import importlib.util
import re
import subprocess
import sys

# 1. 필수 패키지 자동 설치 (beautifulsoup4 추가)
def ensure_packages():
    required = {
        "flask": "flask",
        "openai": "openai",
        "yt_dlp": "yt-dlp",
        "ddgs": "ddgs",
        "requests": "requests",
        "bs4": "beautifulsoup4",
    }

    missing = []
    for mod_name, pip_name in required.items():
        try:
            __import__(mod_name)
        except ImportError:
            missing.append(pip_name)

    if missing:
        print(f"📦 미설치 패키지 발견: {', '.join(missing)}")
        print("⏳ 자동 설치를 시작합니다... 잠시만 기다려주세요.")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
        except subprocess.CalledProcessError:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--break-system-packages", *missing]
            )
        print("✅ 패키지 설치 완료!\n")

ensure_packages()

from bs4 import BeautifulSoup
from ddgs import DDGS
from flask import Flask, render_template_string, request
from openai import OpenAI
import requests
import yt_dlp

app = Flask(__name__)

# ==========================================================
# [설정 영역] 집 PC의 Tailscale IP와 포트, 모델명
# ==========================================================
SERVER_IP = "100.125.142.108"
SERVER_PORT = "8080"
TAILSCALE_URL = "http://" + SERVER_IP + ":" + SERVER_PORT + "/v1"
LOCAL_MODEL_NAME = "Qwen4-35B-A3B-FP8"

client = OpenAI(
    base_url=TAILSCALE_URL,
    api_key="not-needed",
    timeout=180.0,
)

# 2. 네이버 증권 직접 조회 (정확한 한국 주식 코드, 시세, PER/PBR, 목표주가, 재무 요약)
def get_stock_data(company_name: str) -> str:
    print(f"[1/4] '{company_name}' 네이버 증권 공식 데이터 조회 중...", flush=True)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    naver_host = "finance.naver" + ".com"
    code = None

    # (1) 6자리 종목코드가 직접 입력된 경우
    if re.fullmatch(r"\d{6}", company_name.strip()):
        code = company_name.strip()
    else:
        # (2) 네이버 증권 자동완성 API로 정확한 종목코드 추출
        try:
            ac_host = "ac.finance.naver" + ".com"
            ac_url = "https://" + ac_host + "/ac?q=" + requests.utils.quote(company_name) + "&q_enc=utf-8&st=111&frm=stock&r_format=json&r_enc=utf-8&r_unicode=0&t_koreng=1&r_lt=111"
            res = requests.get(ac_url, headers=headers, timeout=5).json()
            items = res.get("items", [[]])[0]
            if items:
                code = items[0][0][0]  # 첫 번째 일치 종목코드 (예: 007700)
        except Exception as e:
            print(f"[!] 종목코드 검색 오류: {e}", flush=True)

    if not code:
        return f"⚠️ '{company_name}'의 한국 상장 종목코드를 찾지 못했습니다. 6자리 종목코드(예: 007700)로 검색해 보세요.\n"

    try:
        main_url = "https://" + naver_host + "/item/main.naver?code=" + code
        resp = requests.get(main_url, headers=headers, timeout=8)
        soup = BeautifulSoup(resp.text, "html.parser")

        # 기업명 확인
        wrap_company = soup.select_one(".wrap_company h2 a")
        exact_name = wrap_company.text.strip() if wrap_company else company_name

        # 현재가 및 전일대비
        today_box = soup.select_one(".no_today .blind")
        current_price = today_box.text.strip() if today_box else "조회 불가"

        exday_boxes = soup.select(".no_exday .blind")
        change_val = exday_boxes[0].text.strip() if len(exday_boxes) > 0 else "-"
        change_rate = exday_boxes[1].text.strip() if len(exday_boxes) > 1 else "-"

        # 투자정보 테이블 (시가총액, PER, PBR, 배당수익률, 목표주가)
        def get_text_by_id(el_id):
            el = soup.select_one(f"#{el_id}")
            return el.text.strip() if el else "정보 없음"

        market_sum = re.sub(r"\s+", " ", get_text_by_id("_market_sum")) + "억 원"
        per = get_text_by_id("_per")
        pbr = get_text_by_id("_pbr")
        dvr = get_text_by_id("_dvr")

        # 투자의견 및 증권사 목표주가 추출
        target_price = "컨센서스 없음"
        for tr in soup.select(".rwidth tr"):
            th = tr.select_one("th")
            td = tr.select_one("td")
            if th and td and "목표주가" in th.text:
                target_price = re.sub(r"\s+", " ", td.text.strip())
                break

        # 기업개요 요약 추출
        summary_ps = [p.text.strip() for p in soup.select("#summary_info p")]
        corp_summary = "\n".join(summary_ps) if summary_ps else "기업개요 정보 없음"

        # 최근 실적 테이블 (매출액, 영업이익, 당기순이익) 파싱
        fin_summary = ""
        cop_table = soup.select_one(".cop_analysis table")
        if cop_table:
            rows = cop_table.select("tr")
            headers_row = [th.text.strip() for th in rows[1].select("th")] if len(rows) > 1 else []
            fin_summary += f"기간 구분: {' | '.join(headers_row[:6])}\n"
            for tr in rows[2:6]:  # 매출액, 영업이익, 당기순이익, 영업이익률
                th = tr.select_one("th")
                tds = [td.text.strip() for td in tr.select("td")[:6]]
                if th and tds:
                    fin_summary += f"- {th.text.strip()}: {' | '.join(tds)}\n"

        return f"""
[네이버 증권 공식 실시간 데이터 - {exact_name} ({code})]
- 현재 주가: {current_price}원 (전일 대비 {change_val}원 / {change_rate}%)
- 시가총액: {market_sum}
- PER: {per}배 | PBR: {pbr}배 | 배당수익률: {dvr}%
- 증권사 평균 목표주가: {target_price}

[공식 기업 개요 (FnGuide 기준)]
{corp_summary}

[최근 연간/분기 실적 추이 (단위: 억원)]
{fin_summary}
"""
    except Exception as e:
        return f"⚠️ 네이버 증권 데이터 파싱 오류 ({code}): {e}\n"


# 3. 다각도 심층 웹 검색 함수
def get_deep_web_search(company_name: str) -> str:
    print(f"[2/4] '{company_name}' 실적·리포트·뉴스 다중 웹 검색 중...", flush=True)
    queries = [
        ("기업 개요 및 최근 실적/재무", f"{company_name} 주가 실적 매출 영업이익"),
        ("증권사 리포트 및 목표주가 전망", f"{company_name} 목표주가 증권사 리포트 전망"),
        ("최신 핵심 뉴스 및 호재·악재", f"{company_name} 특징주 공시 호재 악재 뉴스"),
    ]
    collected = ""
    try:
        with DDGS(timeout=10) as ddgs:
            for category, q in queries:
                collected += f"\n### [{category}]\n"
                results = list(ddgs.text(q, region="kr-kr", max_results=4))
                for r in results:
                    collected += f"- {r.get('title')}: {r.get('body')} (출처: {r.get('href')})\n"
    except Exception as e:
        collected += f"\n(일부 웹 검색 오류: {e})\n"
    return collected

# 4. Qwen4-35B 심층 투자 리서치 분석 함수
def ai_stock_research(query: str) -> str:
    stock_metrics = get_stock_data(query)
    web_context = get_deep_web_search(query)

    print("[3/4] 집 PC Qwen4-35B에 심층 기업분석 및 주가전망 요청 전송 중...", flush=True)
    prompt = f"""
당신은 여의도 증권사 수석 애널리스트입니다. 아래 제공된 [실시간 시장 데이터]와 [다중 웹 검색 자료]를 종합하여 '{query}'에 대한 심층 기업 분석 및 주가 전망 보고서를 작성하세요.
추측이나 빈약한 일반론을 피하고, 제공된 수치와 팩트를 근거로 구체적이고 냉철하게 분석하세요.

{stock_metrics}

[다중 웹 검색 자료]
{web_context}

---
반드시 아래 목차와 형식을 지켜서 상세하게 작성해 주세요:

## 1. 기업 개요 및 핵심 비즈니스 모델
- 주력 사업 구조, 지배구조(지주사/자회사 관계 등), 핵심 매출원 요약

## 2. 현재 주가 및 밸류에이션 진단
- 제공된 실시간 주가, 시가총액, PER, PBR, 3개월 주가 흐름을 바탕으로 현재 주가가 저평가/적정/고평가 영역인지 수치로 진단

## 3. 최근 실적 동향 및 핵심 모멘텀 (호재 vs 악재)
- **긍정적 요인 (상승 동력):** 실적 개선, 주주환원(배당/자사주), 신사업, 수급 등 구체적 근거
- **리스크 요인 (하락/주의 요인):** 실적 부진, 자회사 리스크, 업황 둔화, 규제 등 구체적 근거

## 4. 향후 주가 시나리오 및 대응 전략
- **단기~중기 주가 흐름 전망:** 강세 시나리오 vs 약세 시나리오 구분
- **핵심 체크포인트:** 투자자가 향후 반드시 확인해야 할 공시·지표 3가지
*(※ 마지막에 본 분석은 정보 제공 목적이며 투자 판단의 책임은 본인에게 있다는 점을 1줄로 명시)*
"""
    try:
        response = client.chat.completions.create(
            model=LOCAL_MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": "당신은 데이터와 재무 수치에 기반해 깊이 있는 기업 분석 리포트를 작성하는 전문 애널리스트입니다. 한국어로 상세하고 논리적으로 답변하세요.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=8192,
        )
        print("[4/4] Qwen4-35B 심층 리포트 생성 완료!", flush=True)
        return response.choices[0].message.content or ""
    except Exception as e:
        print(f"[!] 집 서버 오류: {e}", flush=True)
        return f"⚠️ 집 서버({TAILSCALE_URL}) 연결 오류:\n{e}"
        yf_search_host = "https://yahoo.com"
        url = "https://" + yf_search_host + "/v1/finance/search?q=" + requests.utils.quote(company_name)
# 5. 유튜브 동영상 검색 함수
def get_youtube_videos(query: str, max_results: int = 4):
    ydl_opts = {
        "quiet": True,
        "extract_flat": True,
        "skip_download": True,
    }
    videos = []
    yt_watch = "http://www.youtube" + ".com/watch?v="
    yt_thumb = "http://i.ytimg" + ".com/vi/"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{query} 주가 전망", download=False) or {}
        for entry in info.get("entries") or []:
            if not entry:
                continue
            vid_id = entry.get("id")
            if vid_id:
                videos.append(
                    {
                        "title": entry.get("title"),
                        "url": yt_watch + vid_id,
                        "thumbnail": yt_thumb + vid_id + "/hqdefault.jpg",
                        "channel": entry.get("uploader", "YouTube"),
                    }
                )
    return videos

# 6. 모바일 웹 화면 템플릿 (자체 마크다운 변환기 내장 - 외부 CDN 의존성 제거)
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI 기업분석 & 주가 리서치</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #f0f2f5; margin: 0; padding: 14px; color: #1c1e21; }
        h2 { text-align: center; color: #1a73e8; margin: 8px 0 16px; font-size: 20px; }
        form { display: flex; gap: 8px; margin-bottom: 16px; }
        input[type="text"] { flex: 1; padding: 12px 16px; border: 1px solid #ccd0d5; border-radius: 24px; font-size: 16px; outline: none; background: white; }
        button { padding: 12px 20px; background: #1a73e8; color: white; border: none; border-radius: 24px; font-size: 15px; font-weight: bold; cursor: pointer; }
        #loading { display: none; text-align: center; padding: 24px; background: white; border-radius: 14px; margin-bottom: 16px; color: #1a73e8; font-weight: bold; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .card { background: white; border-radius: 14px; padding: 18px; margin-bottom: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .report-box { line-height: 1.7; font-size: 15px; word-break: keep-all; white-space: pre-wrap; }
        .report-box h2 { text-align: left; font-size: 17px; color: #0d47a1; border-bottom: 2px solid #e8f0fe; padding-bottom: 6px; margin: 20px 0 10px; }
        .report-box h3 { font-size: 15px; color: #1a73e8; margin: 14px 0 8px; }
        .video-item { display: flex; gap: 12px; margin-bottom: 12px; text-decoration: none; color: inherit; align-items: center; }
        .video-item img { width: 120px; height: 68px; object-fit: cover; border-radius: 8px; flex-shrink: 0; }
        .video-title { font-size: 14px; font-weight: bold; margin-bottom: 4px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        .video-channel { font-size: 12px; color: #666; }
    </style>
</head>
<body>
    <h2>📈 AI 기업분석 & 주가 전망</h2>
    <form method="GET" action="/" onsubmit="document.getElementById('loading').style.display='block';">
        <input type="text" name="q" placeholder="기업명 또는 종목코드 입력 (예: F&F홀딩스)" value="{{ query }}" required>
        <button type="submit">분석</button>
    </form>

    <div id="loading">⏳ 실시간 주가·공시·리포트 수집 및 Qwen4-35B 심층 분석 중...<br><span style="font-size:13px; color:#666; font-weight:normal;">(약 20~40초 소요됩니다)</span></div>

    {% if query %}
        <div class="card">
            <div id="report-content" class="report-box">{{ ai_result }}</div>
        </div>

        <div class="card">
            <h3 style="margin-top:0; color:#333;">🎬 관련 주가 전망 영상</h3>
            {% for v in videos %}
            <a class="video-item" href="{{ v.url }}" target="_blank">
                <img src="{{ v.thumbnail }}" alt="썸네일">
                <div>
                    <div class="video-title">{{ v.title }}</div>
                    <div class="video-channel">{{ v.channel }}</div>
                </div>
            </a>
            {% endfor %}
        </div>

        <script>
            const box = document.getElementById('report-content');
            let html = box.innerHTML
                .replace(/^### (.*$)/gim, '<h3>$1</h3>')
                .replace(/^## (.*$)/gim, '<h2>$1</h2>')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
            box.innerHTML = html;
        </script>
    {% endif %}
</body>
</html>
"""

@app.route("/")
def home():
    query = request.args.get("q", "").strip()
    ai_result = ""
    videos = []
    if query:
        ai_result = ai_stock_research(query)
        videos = get_youtube_videos(query)
    return render_template_string(HTML_TEMPLATE, query=query, ai_result=ai_result, videos=videos)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
