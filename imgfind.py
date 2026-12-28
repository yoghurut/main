import os
import subprocess
import sys
from urllib.parse import urlparse


def ensure_packages(packages: list[str]) -> None:
    for pkg in packages:
        try:
            __import__(pkg)
        except ImportError:
            print(f"'{pkg}' 패키지가 없어 pip로 설치합니다...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])


ensure_packages(["ddgs", "requests"])

import requests
from ddgs import DDGS


def search_and_download_image(keyword: str, save_dir: str = "downloads") -> str | None:
    os.makedirs(save_dir, exist_ok=True)

    with DDGS() as ddgs:
        results = list(ddgs.images(keyword, max_results=5))

    if not results:
        print("검색 결과가 없습니다.")
        return None

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }

    for idx, item in enumerate(results, start=1):
        img_url = item.get("image")
        if not img_url:
            continue

        try:
            resp = requests.get(img_url, headers=headers, timeout=10)
            resp.raise_for_status()

            content_type = resp.headers.get("Content-Type", "")
            if "image" not in content_type:
                continue

            ext = os.path.splitext(urlparse(img_url).path)[1].lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                ext = ".jpg"

            safe_keyword = "".join(
                c for c in keyword if c.isalnum() or c in (" ", "_", "-")
            ).strip()
            file_path = os.path.join(save_dir, f"{safe_keyword or 'image'}_{idx}{ext}")

            with open(file_path, "wb") as f:
                f.write(resp.content)

            return file_path
        except requests.RequestException:
            continue

    print("이미지를 다운로드할 수 있는 유효한 URL을 찾지 못했습니다.")
    return None


if __name__ == "__main__":
    keyword = input("키워드를 입력하세요: ").strip()
    saved_path = search_and_download_image(keyword)
    if saved_path:
        print(f"저장 완료: {saved_path}")
