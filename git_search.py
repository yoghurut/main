import sys
import subprocess
import importlib.util

def ensure_package(import_name, pip_name=None):
    if pip_name is None:
        pip_name = import_name
    if importlib.util.find_spec(import_name) is None:
        print(f"[안내] '{pip_name}' 라이브러리가 없어 자동 설치를 진행합니다...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])
        except Exception as e:
            print(f"[오류] '{pip_name}' 설치 실패: {e}")
            sys.exit(1)

ensure_package("requests")
ensure_package("deep_translator", "deep-translator")

import requests
from deep_translator import GoogleTranslator
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
import threading
import base64
import re
import time

class GitHubSearchApp:
    def __init__(self, root):
        self.root = root
        self.root.title("GitHub 오픈소스 고급 검색기 (한글 번역 + README.md 뷰어)")
        self.root.geometry("1050x780")
        self.root.configure(padx=15, pady=15)

        self.setup_ui()

    def setup_ui(self):
        # 1. 검색 조건 프레임
        filter_frame = ttk.LabelFrame(self.root, text=" 검색 필터 설정 ", padding=(15, 10))
        filter_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(filter_frame, text="검색 키워드:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.keyword_var = tk.StringVar(value="automation")
        keyword_entry = ttk.Entry(filter_frame, textvariable=self.keyword_var, width=28)
        keyword_entry.grid(row=0, column=1, sticky="w", padx=5, pady=5)
        keyword_entry.bind("<Return>", lambda e: self.start_search())

        ttk.Label(filter_frame, text="프로그래밍 언어:").grid(row=0, column=2, sticky="w", padx=(15, 5), pady=5)
        self.lang_var = tk.StringVar(value="전체")
        lang_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.lang_var,
            values=["전체", "Python", "JavaScript", "TypeScript", "C#", "C++", "Java", "Go", "Rust", "Shell", "Batchfile"],
            width=15
        )
        lang_combo.grid(row=0, column=3, sticky="w", padx=5, pady=5)

        ttk.Label(filter_frame, text="최소 Stars (>):").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.stars_var = tk.StringVar(value="100")
        ttk.Entry(filter_frame, textvariable=self.stars_var, width=15).grid(row=1, column=1, sticky="w", padx=5, pady=5)

        ttk.Label(filter_frame, text="업데이트 이후 (YYYY-MM-DD):").grid(row=1, column=2, sticky="w", padx=(15, 5), pady=5)
        self.pushed_var = tk.StringVar(value="2025-01-01")
        ttk.Entry(filter_frame, textvariable=self.pushed_var, width=17).grid(row=1, column=3, sticky="w", padx=5, pady=5)

        ttk.Label(filter_frame, text="정렬 기준:").grid(row=1, column=4, sticky="w", padx=(15, 5), pady=5)
        self.sort_var = tk.StringVar(value="인기순 (Most stars)")
        sort_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.sort_var,
            values=["인기순 (Most stars)", "최신 업데이트순 (Recently updated)"],
            state="readonly",
            width=26
        )
        sort_combo.grid(row=1, column=5, sticky="w", padx=5, pady=5)

        self.search_btn = ttk.Button(filter_frame, text="검색 실행", command=self.start_search)
        self.search_btn.grid(row=0, column=5, sticky="e", padx=5, pady=5)

        self.query_label = ttk.Label(
            self.root,
            text="검색 준비 완료 (한 번 클릭: README.md 한글 번역 보기 / 더블클릭: GitHub 웹페이지 이동)",
            foreground="#333333"
        )
        self.query_label.pack(fill="x", pady=(0, 5))

        # 2. 검색 결과 테이블 (Treeview)
        tree_frame = ttk.Frame(self.root)
        tree_frame.pack(fill="both", expand=True)

        columns = ("name", "stars", "language", "updated", "description", "url", "raw_desc")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse", height=11)

        self.tree.heading("name", text="저장소 이름 (Author/Repo)")
        self.tree.heading("stars", text="Stars ⭐")
        self.tree.heading("language", text="언어")
        self.tree.heading("updated", text="최근 업데이트")
        self.tree.heading("description", text="한글 설명 요약")

        self.tree.column("name", width=210, anchor="w")
        self.tree.column("stars", width=80, anchor="center")
        self.tree.column("language", width=90, anchor="center")
        self.tree.column("updated", width=100, anchor="center")
        self.tree.column("description", width=510, anchor="w")
        self.tree.column("url", width=0, stretch=False)
        self.tree.column("raw_desc", width=0, stretch=False)

        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self.on_select_repo)
        self.tree.bind("<Double-1>", self.open_selected_url)

        # 3. 하단 README.md 한글 번역 스크롤 뷰어
        detail_frame = ttk.LabelFrame(self.root, text=" 선택한 프로젝트 README.md 안내서 (한글 자동 번역) ", padding=(10, 8))
        detail_frame.pack(fill="both", expand=True, pady=(10, 0))

        text_container = ttk.Frame(detail_frame)
        text_container.pack(fill="both", expand=True)

        self.detail_text = tk.Text(
            text_container,
            height=12,
            wrap="word",
            font=("맑은 고딕", 10),
            bg="#FAFAFA",
            padx=8,
            pady=8
        )
        readme_scroll = ttk.Scrollbar(text_container, orient="vertical", command=self.detail_text.yview)
        self.detail_text.configure(yscrollcommand=readme_scroll.set)

        self.detail_text.pack(side="left", fill="both", expand=True)
        readme_scroll.pack(side="right", fill="y")

        self.detail_text.insert("1.0", "위 목록에서 프로젝트를 클릭하면 해당 저장소의 README.md 문서를 가져와 한글로 번역해 보여줍니다.")
        self.detail_text.config(state="disabled")
    def build_query(self):
        parts = []
        kw = self.keyword_var.get().strip()
        if kw:
            parts.append(kw)

        lang = self.lang_var.get().strip()
        if lang and lang != "전체":
            parts.append(f"language:{lang}")

        stars = self.stars_var.get().strip()
        if stars.isdigit():
            parts.append(f"stars:>{stars}")

        pushed = self.pushed_var.get().strip()
        if pushed:
            parts.append(f"pushed:>{pushed}")

        return " ".join(parts)

    def translate_to_korean(self, text):
        if not text or text == "설명 없음":
            return "설명 없음"
        clean_text = text.strip()
        if not clean_text:
            return ""

        # 1차 시도: Google 무료 웹 번역 (브라우저 헤더 포함)
        try:
            url = "".join(["https", "://", "translate.", "googleapis.", "com", "/translate_a/single"])
            params = {
                "client": "gtx",
                "sl": "en",
                "tl": "ko",
                "dt": "t",
                "q": clean_text[:1500]
            }
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            r = requests.get(url, params=params, headers=headers, timeout=8)
            if r.status_code == 200:
                data = r.json()
                translated = "".join([part[0] for part in data[0] if part[0]])
                if translated and translated.strip() != clean_text:
                    return translated.strip()
        except Exception as e:
            print(f"[1차 번역 실패] {e}")

        # 2차 시도: deep-translator 라이브러리
        try:
            res = GoogleTranslator(source="en", target="ko").translate(clean_text[:1500])
            if res and res.strip() != clean_text:
                return res.strip()
        except Exception as e:
            print(f"[2차 번역 실패] {e}")

        # 3차 시도: MyMemory 무료 공개 번역 API (백업용)
        try:
            mm_url = "".join(["https", "://", "api.", "mymemory.", "translated.", "net", "/get"])
            mm_params = {"q": clean_text[:450], "langpair": "en|ko"}
            r = requests.get(mm_url, params=mm_params, timeout=8)
            if r.status_code == 200:
                translated = r.json().get("responseData", {}).get("translatedText", "")
                if translated and translated.strip() != clean_text:
                    return translated.strip()
        except Exception as e:
            print(f"[3차 번역 실패] {e}")

        return clean_text



    def start_search(self):
        query = self.build_query()
        if not query:
            messagebox.showwarning("입력 오류", "검색 키워드나 필터 조건을 최소 1개 이상 입력하세요.")
            return

        self.search_btn.config(state="disabled")
        self.query_label.config(text=f"검색 및 한글 번역 중... 잠시만 기다려 주세요. [ {query} ]")

        for item in self.tree.get_children():
            self.tree.delete(item)

        threading.Thread(target=self.fetch_github_repos, args=(query,), daemon=True).start()

    def fetch_github_repos(self, query):
        sort_param = "stars" if "Most stars" in self.sort_var.get() else "updated"
        api_url = "".join(["https", "://", "api.", "github.", "com", "/search/repositories"])
        params = {
            "q": query,
            "sort": sort_param,
            "order": "desc",
            "per_page": 20
        }
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "Python-GitHub-Search-GUI"
        }

        try:
            response = requests.get(api_url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            items = data.get("items", [])
            total_count = data.get("total_count", 0)

            raw_list = [(repo.get("description") or "설명 없음").replace("\n", " ") for repo in items]
            joined_text = "\n|||\n".join(raw_list)
            translated_joined = self.translate_to_korean(joined_text)
            ko_list = [s.strip() for s in translated_joined.split("|||")]

            processed_items = []
            for idx, repo in enumerate(items):
                raw_desc = raw_list[idx]
                ko_desc = ko_list[idx] if idx < len(ko_list) and ko_list[idx] else self.translate_to_korean(raw_desc)
                processed_items.append((repo, ko_desc, raw_desc))

            self.root.after(0, self.update_results, processed_items, total_count, query)
        except Exception as e:
            self.root.after(0, self.handle_error, str(e))

    def update_results(self, processed_items, total_count, query):
        for repo, ko_desc, raw_desc in processed_items:
            full_name = repo.get("full_name", "")
            stars = f"{repo.get('stargazers_count', 0):,}"
            lang = repo.get("language") or "-"
            updated = repo.get("pushed_at", "")[:10]
            html_url = repo.get("html_url", "")

            self.tree.insert("", "end", values=(full_name, stars, lang, updated, ko_desc, html_url, raw_desc))

        self.query_label.config(
            text=f"검색 완료: 총 {total_count:,}개 중 상위 {len(processed_items)}개 표시 (클릭: README.md 한글 번역 / 더블클릭: 브라우저 열기)"
        )
        self.search_btn.config(state="normal")

    def handle_error(self, error_msg):
        self.query_label.config(text="검색 실패 (요청 제한 또는 네트워크 오류)")
        self.search_btn.config(state="normal")
        messagebox.showerror("검색 오류", f"요청 중 오류가 발생했습니다:\n{error_msg}")

    def clean_markdown(self, md_text):
        text = re.sub(r'<[^>]+>', '', md_text)
        text = re.sub(r'!\[[^\]]*\]\([^\)]+\)', '', text)
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        text = re.sub(r'```[\s\(\S\)]*?```', '[코드 예제 생략]', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def on_select_repo(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        values = self.tree.item(selected[0], "values")
        full_name, stars, lang, updated, ko_desc, html_url, raw_desc = values

        self.set_detail_text(
            f"■ 프로젝트: {full_name}  |  언어: {lang}  |  Stars: {stars}\n"
            f"■ 한글 요약: {ko_desc}\n\n"
            f"⏳ GitHub에서 '{full_name}'의 README.md 문서를 불러와 한글로 번역하는 중입니다..."
        )

        threading.Thread(
            target=self.fetch_and_translate_readme,
            args=(full_name, lang, stars, ko_desc, html_url),
            daemon=True
        ).start()

    def fetch_and_translate_readme(self, full_name, lang, stars, ko_desc, html_url):
        readme_api = "".join(["https", "://", "api.", "github.", "com", f"/repos/{full_name}/readme"])
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "Python-GitHub-Search-GUI"
        }

        try:
            res = requests.get(readme_api, headers=headers, timeout=10)
            if res.status_code == 404:
                body = "이 저장소에는 작성된 README.md 파일이 없습니다."
            else:
                res.raise_for_status()
                content_b64 = res.json().get("content", "")
                raw_md = base64.b64decode(content_b64).decode("utf-8", errors="ignore")
                cleaned_md = self.clean_markdown(raw_md)

                target_text = cleaned_md[:2500]
                chunks = [target_text[i:i+1200] for i in range(0, len(target_text), 1200)]
                translated_chunks = []
                for chunk in chunks:
                    translated_chunks.append(self.translate_to_korean(chunk))
                    time.sleep(0.2)

                body = "\n".join(translated_chunks)
                if len(cleaned_md) > 2500:
                    body += "\n\n... (이하 내용은 더블클릭하여 GitHub 웹페이지에서 전체 확인 가능)"

        except Exception as e:
            body = f"README.md를 불러오는 중 오류가 발생했습니다: {e}"

        final_output = (
            f"■ 프로젝트: {full_name}  |  언어: {lang}  |  Stars: {stars}  |  주소: {html_url}\n"
            f"■ 한줄 요약: {ko_desc}\n"
            f"====================================================================================================\n"
            f"📄 [README.md 상세 설명 - 한글 번역]\n\n"
            f"{body}"
        )
        self.root.after(0, self.set_detail_text, final_output)

    def set_detail_text(self, text):
        self.detail_text.config(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.config(state="disabled")

    def open_selected_url(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        values = self.tree.item(selected[0], "values")
        if len(values) >= 6 and values[5]:
            webbrowser.open(values[5])

if __name__ == "__main__":
    root = tk.Tk()
    app = GitHubSearchApp(root)
    root.mainloop()

