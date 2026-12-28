import importlib.util
import os
import subprocess
import sys


def ensure_packages():
    required = {
        "flask": "flask",
        "google.genai": "google-genai",
        "yt_dlp": "yt-dlp",
        "dotenv": "python-dotenv",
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


from dotenv import load_dotenv
from flask import Flask, render_template_string, request
from google import genai
from google.genai import types
import yt_dlp

from pathlib import Path
from dotenv import load_dotenv

# findapp.py와 똑같은 폴더에 있는 .env 파일을 무조건 찾아서 로드
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

app = Flask(__name__)


GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("❌ .env 파일에서 GEMINI_API_KEY를 찾을 수 없습니다. 파이썬 파일과 같은 폴더에 .env 파일이 있는지 확인하세요.")

client = genai.Client(api_key=GEMINI_API_KEY)



def ai_web_review(query: str) -> str:
    prompt = f"""
    '{query}'에 대해 웹 검색 자료를 바탕으로 교차 검토해서 아래 형식으로 정리해줘:
    1. 핵심 요약 (3~4줄)
    2. 주요 상세 내용 및 팩트 체크(검토 의견)
    3. 참고할 만한 키워드나 출처 요약
    """
    response = client.models.generate_content(
        model="gemini-helium",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())]
        ),
    )
    return response.text or ""


def get_youtube_videos(query: str, max_results: int = 4):
    ydl_opts = {
        "quiet": True,
        "extract_flat": True,
        "skip_download": True,
    }
    videos = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False) or {}
        for entry in info.get("entries") or []:
            if not entry:
                continue
            vid_id = entry.get("id")
            if vid_id:
                videos.append(
                    {
                        "title": entry.get("title"),
                        "url": f"https://www.youtube.com/watch?v={vid_id}",
                        "thumbnail": f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
                        "channel": entry.get("uploader", "YouTube"),
                    }
                )
    return videos


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>나만의 AI 검색기</title>
    <style>
        body { font-family: sans-serif; background: #f4f6f9; margin: 0; padding: 16px; color: #222; }
        h2 { text-align: center; color: #1a73e8; margin-bottom: 16px; }
        form { display: flex; gap: 8px; margin-bottom: 20px; }
        input[type="text"] { flex: 1; padding: 12px; border: 1px solid #ccc; border-radius: 24px; font-size: 16px; outline: none; }
        button { padding: 12px 20px; background: #1a73e8; color: white; border: none; border-radius: 24px; font-size: 16px; font-weight: bold; }
        .card { background: white; border-radius: 14px; padding: 16px; margin-bottom: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .ai-box { white-space: pre-wrap; line-height: 1.6; font-size: 15px; }
        .video-item { display: flex; gap: 12px; margin-bottom: 12px; text-decoration: none; color: inherit; align-items: center; }
        .video-item img { width: 120px; height: 68px; object-fit: cover; border-radius: 8px; flex-shrink: 0; }
        .video-title { font-size: 14px; font-weight: bold; margin-bottom: 4px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        .video-channel { font-size: 12px; color: #666; }
    </style>
</head>
<body>
    <h2>🔍 AI 리서치 & 영상 검색</h2>
    <form method="GET" action="/">
        <input type="text" name="q" placeholder="검색할 단어를 입력하세요..." value="{{ query }}" required>
        <button type="submit">검색</button>
    </form>

    {% if query %}
        <div class="card">
            <h3>🤖 AI 웹 자료 검토 결과</h3>
            <div class="ai-box">{{ ai_result }}</div>
        </div>

        <div class="card">
            <h3>🎬 관련 동영상</h3>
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
        ai_result = ai_web_review(query)
        videos = get_youtube_videos(query)
    return render_template_string(HTML_TEMPLATE, query=query, ai_result=ai_result, videos=videos)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
