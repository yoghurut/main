
import os
from flask import Flask, jsonify, render_template_string, request, send_from_directory
from yt_dlp import YoutubeDL

app = Flask(__name__)
DOWNLOAD_FOLDER = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# 모바일 최적화 웹 GUI 화면 (HTML/CSS/JS 통합)
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>유튜브 다운로더</title>
    <style>
        * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        body { background: #f4f6f9; margin: 0; padding: 20px; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .card { background: white; width: 100%; max-width: 420px; padding: 28px 24px; border-radius: 20px; box-shadow: 0 8px 24px rgba(0,0,0,0.08); }
        h2 { margin: 0 0 20px 0; font-size: 22px; color: #111; text-align: center; }
        label { display: block; font-size: 14px; font-weight: 600; color: #444; margin-bottom: 8px; }
        input[type="text"] { width: 100%; padding: 14px; font-size: 16px; border: 1.5px solid #ddd; border-radius: 12px; outline: none; margin-bottom: 20px; }
        input[type="text"]:focus { border-color: #2563eb; }
        .radio-group { display: flex; gap: 10px; margin-bottom: 24px; }
        .radio-box { flex: 1; position: relative; }
        .radio-box input { display: none; }
        .radio-box span { display: block; text-align: center; padding: 14px 10px; border: 1.5px solid #ddd; border-radius: 12px; font-size: 15px; font-weight: 600; color: #555; cursor: pointer; transition: 0.2s; }
        .radio-box input:checked + span { border-color: #2563eb; background: #eff6ff; color: #2563eb; }
        button { width: 100%; padding: 16px; font-size: 16px; font-weight: 700; color: white; background: #2563eb; border: none; border-radius: 12px; cursor: pointer; transition: 0.2s; }
        button:disabled { background: #93c5fd; cursor: not-allowed; }
        .status { margin-top: 18px; font-size: 14px; line-height: 1.5; text-align: center; color: #555; word-break: keep-all; }
        .save-link { display: inline-block; margin-top: 12px; padding: 12px 18px; background: #16a34a; color: white; text-decoration: none; border-radius: 10px; font-weight: 600; }
    </style>
</head>
<body>
    <div class="card">
        <h2>📥 유튜브 다운로더</h2>
        
        <label>검색 키워드 또는 유튜브 링크</label>
        <input type="text" id="keyword" placeholder="예: 아이유 밤편지">

        <label>다운로드 형식</label>
        <div class="radio-group">
            <label class="radio-box">
                <input type="radio" name="media" value="video" checked>
                <span>🎬 비디오</span>
            </label>
            <label class="radio-box">
                <input type="radio" name="media" value="audio">
                <span>🎵 오디오(MP3)</span>
            </label>
        </div>

        <button id="btn" onclick="startDownload()">다운로드 시작</button>
        <div id="status" class="status">키워드를 입력하고 버튼을 눌러주세요.</div>
    </div>

    <script>
        async function startDownload() {
            const keyword = document.getElementById('keyword').value.trim();
            const media = document.querySelector('input[name="media"]:checked').value;
            const btn = document.getElementById('btn');
            const status = document.getElementById('status');

            if (!keyword) {
                alert('검색할 키워드나 URL을 입력해주세요!');
                return;
            }

            btn.disabled = true;
            btn.innerText = '검색 및 변환 중...';
            status.innerHTML = '⏳ 영상을 찾아 처리하고 있습니다.<br>잠시만 기다려주세요...';

            try {
                const res = await fetch('/api/download', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ keyword, media })
                });
                const data = await res.json();

                if (data.success) {
                    status.innerHTML = `✅ <b>${data.title}</b> 준비 완료!<br>
                        <a class="save-link" href="${data.file_url}">📲 내 휴대폰에 파일 저장하기</a>`;
                    // 브라우저 다운로드 자동 실행 (휴대폰 Download 폴더에 저장됨)
                    window.location.href = data.file_url;
                } else {
                    status.innerHTML = `❌ 오류: ${data.error}`;
                }
            } catch (err) {
                status.innerHTML = '❌ 서버와 통신 중 오류가 발생했습니다.';
            } finally {
                btn.disabled = false;
                btn.innerText = '다운로드 시작';
            }
        }
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/download", methods=["POST"])
def api_download():
    data = request.get_json()
    keyword = data.get("keyword", "").strip()
    media = data.get("media", "video")

    if not keyword:
        return jsonify({"success": False, "error": "키워드가 비어 있습니다."})

    ydl_opts = {
        "outtmpl": os.path.join(DOWNLOAD_FOLDER, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "default_search": "ytsearch1",  # 키워드 입력 시 첫 번째 검색 결과 자동 선택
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
            info = ydl.extract_info(keyword, download=True)

            if not info:
                return jsonify(
                    {"success": False, "error": "검색 결과가 없습니다."}
                )

            entry = info["entries"][0] if "entries" in info else info
            if not entry:
                return jsonify(
                    {"success": False, "error": "영상을 찾을 수 없습니다."}
                )

            # 최종 생성된 파일명 확인
            if entry.get("requested_downloads"):
                filepath = entry["requested_downloads"][0]["filepath"]
            else:
                filepath = ydl.prepare_filename(entry)

            filename = os.path.basename(filepath)
            title = entry.get("title", filename)

            return jsonify(
                {
                    "success": True,
                    "title": title,
                    "file_url": f"/files/{filename}",
                }
            )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/files/<path:filename>")
def download_file(filename):
    return send_from_directory(DOWNLOAD_FOLDER, filename, as_attachment=True)


if __name__ == "__main__":
    print("✅ 서버가 실행되었습니다! 브라우저에서 http://127.0.0.1:5000 으로 접속하세요.")
    app.run(host="127.0.0.1", port=5000)