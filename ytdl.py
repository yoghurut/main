import os
from flask import Flask, jsonify, render_template_string, request, send_from_directory
from yt_dlp import YoutubeDL

app = Flask(__name__)
DOWNLOAD_FOLDER = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

HTML_PAGE = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>유튜브 다운로더</title>
    <style>
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: #f4f6f9; margin: 0; padding: 20px; display: flex; justify-content: center; align-items: flex-start; min-height: 100vh; }
        .card { background: white; width: 100%; max-width: 440px; padding: 26px 22px; border-radius: 20px; box-shadow: 0 8px 24px rgba(0,0,0,0.08); margin-top: 10px; }
        h2 { margin: 0 0 20px 0; font-size: 22px; color: #111; text-align: center; }
        label { display: block; font-size: 14px; font-weight: 600; color: #444; margin-bottom: 8px; }
        input[type="text"] { width: 100%; padding: 14px; font-size: 16px; border: 1.5px solid #ddd; border-radius: 12px; outline: none; margin-bottom: 18px; }
        input[type="text"]:focus { border-color: #2563eb; }
        .radio-group { display: flex; gap: 10px; margin-bottom: 20px; }
        .radio-box { flex: 1; position: relative; }
        .radio-box input { display: none; }
        .radio-box span { display: block; text-align: center; padding: 13px 10px; border: 1.5px solid #ddd; border-radius: 12px; font-size: 15px; font-weight: 600; color: #555; cursor: pointer; transition: 0.2s; }
        .radio-box input:checked + span { border-color: #2563eb; background: #eff6ff; color: #2563eb; }
        button { width: 100%; padding: 15px; font-size: 16px; font-weight: 700; color: white; background: #2563eb; border: none; border-radius: 12px; cursor: pointer; transition: 0.2s; }
        button:disabled { background: #93c5fd; cursor: not-allowed; }
        
        #status { margin-top: 18px; font-size: 14px; color: #333; text-align: center; line-height: 1.6; }
        .save-link { display: inline-block; margin-top: 10px; padding: 12px 18px; background: #10b981; color: white; text-decoration: none; border-radius: 10px; font-weight: 700; font-size: 15px; }

        #results { margin-top: 20px; display: flex; flex-direction: column; gap: 10px; }
        .result-item { padding: 14px; border: 1.5px solid #e5e7eb; border-radius: 12px; background: #fafafa; cursor: pointer; transition: 0.15s; text-align: left; }
        .result-item:hover, .result-item:active { border-color: #2563eb; background: #eff6ff; }
        .result-title { font-size: 15px; font-weight: 600; color: #111; margin-bottom: 6px; line-height: 1.4; }
        .result-meta { font-size: 12px; color: #666; }
    </style>
</head>
<body>
    <div class="card">
        <h2>🎬 유튜브 다운로더</h2>
        
        <label for="keyword">검색어 또는 유튜브 링크</label>
        <input type="text" id="keyword" placeholder="예: 아이유 밤편지" onkeypress="if(event.key==='Enter') searchVideos()">
        
        <label>저장 형식 선택</label>
        <div class="radio-group">
            <label class="radio-box">
                <input type="radio" name="media" value="video" checked>
                <span>🎥 영상 (MP4)</span>
            </label>
            <label class="radio-box">
                <input type="radio" name="media" value="audio">
                <span>🎵 음원 (MP3)</span>
            </label>
        </div>

        <button id="searchBtn" onclick="searchVideos()">영상 검색 (10개 조회)</button>
        
        <div id="status"></div>
        <div id="results"></div>
    </div>

    <script>
        async function searchVideos() {
            const keyword = document.getElementById('keyword').value.trim();
            const btn = document.getElementById('searchBtn');
            const status = document.getElementById('status');
            const resultsDiv = document.getElementById('results');

            if (!keyword) {
                alert('검색어나 링크를 입력해주세요.');
                return;
            }

            btn.disabled = true;
            btn.innerText = '검색 중...';
            status.innerHTML = '🔍 유튜브에서 검색 결과를 불러오는 중입니다...';
            resultsDiv.innerHTML = '';

            try {
                const res = await fetch('/api/search', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ keyword })
                });
                const data = await res.json();

                if (data.success && data.results.length > 0) {
                    status.innerHTML = '👇 아래 목록에서 다운로드할 영상을 선택하세요.';
                    data.results.forEach((item, index) => {
                        const div = document.createElement('div');
                        div.className = 'result-item';
                        div.innerHTML = `
                            <div class="result-title">${index + 1}. ${item.title}</div>
                            <div class="result-meta">채널: ${item.uploader} · 길이: ${item.duration}</div>
                        `;
                        div.onclick = () => startDownload(item.url, item.title);
                        resultsDiv.appendChild(div);
                    });
                } else {
                    status.innerHTML = `❌ ${data.error || '검색 결과가 없습니다.'}`;
                }
            } catch (err) {
                status.innerHTML = '❌ 검색 중 서버 오류가 발생했습니다.';
            } finally {
                btn.disabled = false;
                btn.innerText = '영상 검색 (10개 조회)';
            }
        }

        async function startDownload(url, title) {
            const media = document.querySelector('input[name="media"]:checked').value;
            const btn = document.getElementById('searchBtn');
            const status = document.getElementById('status');
            const resultsDiv = document.getElementById('results');

            btn.disabled = true;
            resultsDiv.innerHTML = '';
            status.innerHTML = `⏳ <b>${title}</b><br>변환 및 다운로드를 진행 중입니다. 잠시만 기다려주세요...`;
            window.scrollTo({ top: 0, behavior: 'smooth' });

            try {
                const res = await fetch('/api/download', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ url, media })
                });
                const data = await res.json();

                if (data.success) {
                    status.innerHTML = `✅ <b>${data.title}</b> 준비 완료!<br>
                        <a class="save-link" href="${data.file_url}">📲 내 휴대폰에 파일 저장하기</a>`;
                    window.location.href = data.file_url;
                } else {
                    status.innerHTML = `❌ 오류: ${data.error}`;
                }
            } catch (err) {
                status.innerHTML = '❌ 다운로드 중 서버 오류가 발생했습니다.';
            } finally {
                btn.disabled = false;
            }
        }
    </script>
</body>
</html>
"""
def format_duration(seconds):
    if not seconds:
        return "알 수 없음"
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json()
    keyword = data.get("keyword", "").strip()

    if not keyword:
        return jsonify({"success": False, "error": "검색어가 비어 있습니다."})

    query = keyword if keyword.startswith(("http://", "https://")) else f"ytsearch10:{keyword}"

    ydl_opts = {
        "extract_flat": True,
        "quiet": True,
        "noplaylist": True,
    }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(query, download=False)
            entries = info.get("entries", [info]) if info else []

            results = []
            for entry in entries:
                if not entry:
                    continue
                video_id = entry.get("id")
                video_url = entry.get("url") or (f"https://youtube.com{video_id}" if video_id else None)
                if not video_url:
                    continue

                results.append({
                    "title": entry.get("title", "제목 없음"),
                    "url": video_url,
                    "uploader": entry.get("uploader") or entry.get("channel") or "알 수 없음",
                    "duration": format_duration(entry.get("duration")),
                })

            return jsonify({"success": True, "results": results[:10]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/download", methods=["POST"])
def api_download():
    data = request.get_json()
    url = data.get("url", "").strip()
    media = data.get("media", "video")

    if not url:
        return jsonify({"success": False, "error": "영상 주소가 올바르지 않습니다."})

    ydl_opts = {
        "outtmpl": os.path.join(DOWNLOAD_FOLDER, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "restrictfilenames": True,
    }

    if media == "audio":
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]
    else:
        ydl_opts["format"] = "best[ext=mp4]/best"

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                return jsonify({"success": False, "error": "영상을 불러올 수 없습니다."})

            if info.get("requested_downloads"):
                filepath = info["requested_downloads"][0]["filepath"]
            else:
                filepath = ydl.prepare_filename(info)

            filename = os.path.basename(filepath)
            title = info.get("title", filename)

            return jsonify({
                "success": True,
                "title": title,
                "file_url": f"/files/{filename}",
            })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/files/<path:filename>")
def download_file(filename):
    return send_from_directory(DOWNLOAD_FOLDER, filename, as_attachment=True)


if __name__ == "__main__":
    print("✅ 서버가 실행되었습니다! 브라우저에서 http://127.0.0.1:5000 으로 접속하세요.")
    app.run(host="127.0.0.1", port=5000)
