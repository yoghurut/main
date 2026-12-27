# -*- coding: utf-8 -*-
"""통합 소설 스튜디오 + 분석 서버 (Windows 전용)
- 스튜디오(novel_studio.py) + 분석(novel_analyse.py) + 엔진관리(studio_launcher.py) 기능 통합
- AI 백엔드: Ollama(로컬) / amperite(OpenAI 호환, Qwen4-35B-A3B)
- 설정: config.json (백엔드 URL/모델/API키, 엔진 경로)
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request, urllib.error, urllib.parse, json, os, re, webbrowser, threading, traceback, socket, sys, subprocess

PORT = 8765
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

DEFAULT_CONFIG = {
    "backend": "amperite",
    "amperite": {
        "base_url": "http://127.0.0.1:8080",
        "model": "qwen4",
        "api_key": ""
    },
    "ollama": {
        "base_url": "http://127.0.0.1:11434",
        "default_model": "exaone3.5:7.8b",
        "engine_path": r"C:\ollama\ollama.exe",
        "model_path": r"C:\ollama\models"
    }
}

def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # 기본값 병합 (키가 빠져 있어도 동작)
        for k, v in DEFAULT_CONFIG.items():
            if k not in cfg:
                cfg[k] = v
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    cfg[k].setdefault(kk, vv)
        return cfg
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))

def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

CONFIG = load_config()

# ── AI 백엔드 통합 호출 ──
def strip_thinking(raw_text):
    if "</think>" in raw_text:
        return raw_text.split("</think>")[-1].strip()
    return re.sub(r"<think>.*", "", raw_text, flags=re.DOTALL).strip()

def ai_generate(backend, model, system, prompt, num_ctx=4096, num_predict=1500, temperature=0.72):
    """backend: 'ollama' | 'amperite'. 반환: (text, error_msg) — 둘 중 하나."""
    cfg = CONFIG
    try:
        if backend == "amperite":
            base = cfg["amperite"]["base_url"].rstrip("/")
            mdl = model or cfg["amperite"]["model"]
            msgs = []
            if system.strip():
                msgs.append({"role": "system", "content": system})
            msgs.append({"role": "user", "content": prompt})
            payload = {
                "model": mdl,
                "messages": msgs,
                "max_tokens": num_predict,
                "temperature": temperature,
                "top_p": 0.9,
                "stream": False
            }
            headers = {"Content-Type": "application/json"}
            api_key = cfg["amperite"].get("api_key", "")
            if api_key:
                headers["Authorization"] = "Bearer " + api_key
            req = urllib.request.Request(base + "/v1/chat/completions",
                                         data=json.dumps(payload).encode("utf-8"),
                                         headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=300) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            text = res["choices"][0]["message"]["content"]
            return strip_thinking(text), None
        else:  # ollama
            base = cfg["ollama"]["base_url"].rstrip("/")
            mdl = model or cfg["ollama"]["default_model"]
            payload = {
                "model": mdl,
                "system": system,
                "prompt": prompt,
                "stream": False,
                "options": {"num_ctx": num_ctx, "num_predict": num_predict,
                            "temperature": temperature, "top_p": 0.9, "repeat_penalty": 1.15}
            }
            req = urllib.request.Request(base + "/api/generate",
                                         data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=300) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            return strip_thinking(res.get("response", "")), None
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            detail = ""
        return None, f"HTTP {e.code}: {detail}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

def test_connection(backend):
    """연결 테스트. (ok:bool, message:str)"""
    cfg = CONFIG
    try:
        if backend == "amperite":
            base = cfg["amperite"]["base_url"].rstrip("/")
            req = urllib.request.Request(base + "/health", method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            return True, f"연결 성공: {res.get('status','ok')} / {res.get('model','?')}"
        else:
            base = cfg["ollama"]["base_url"].rstrip("/")
            req = urllib.request.Request(base + "/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            names = [m.get("name", "?") for m in res.get("models", [])]
            return True, f"연결 성공: 모델 {len(names)}개"
    except Exception as e:
        return False, f"연결 실패: {type(e).__name__}: {e}"

# ── Ollama 엔진 관리 (Windows) ──
_engine_proc = None

def ollama_models():
    try:
        base = CONFIG["ollama"]["base_url"].rstrip("/")
        req = urllib.request.Request(base + "/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        return [m.get("name", "") for m in res.get("models", [])]
    except Exception:
        return []

def engine_start():
    global _engine_proc
    if _engine_proc and _engine_proc.poll() is None:
        return {"ok": True, "message": "엔진이 이미 실행 중입니다."}
    exe = CONFIG["ollama"]["engine_path"]
    model_dir = CONFIG["ollama"]["model_path"]
    if not os.path.isfile(exe):
        return {"ok": False, "message": f"엔진 파일을 찾을 수 없습니다: {exe}\n설정 탭에서 경로를 확인하세요."}
    env = dict(os.environ)
    env["OLLAMA_MODELS"] = model_dir
    try:
        _engine_proc = subprocess.Popen([exe, "serve"], env=env,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        return {"ok": True, "message": "엔진 시작 명령을 보냈습니다. 잠시 후 모델 목록을 확인하세요."}
    except Exception as e:
        return {"ok": False, "message": f"엔진 시작 실패: {e}"}

def engine_stop():
    global _engine_proc
    try:
        base = CONFIG["ollama"]["base_url"].rstrip("/")
        host = urllib.parse.urlparse(base).hostname or "127.0.0.1"
        port = urllib.parse.urlparse(base).port or 11434
        # ListenOnly 소켓으로 엔진 프로세스 PID 찾기
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        pid = None
        try:
            import ctypes
            from ctypes.wintypes import DWORD
            # netstat 대신 tasklist + PowerShell 대신 Get-NetTCPConnection 사용 (표준 도구만)
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue).OwningProcess | Select-Object -First 1"],
                capture_output=True, text=True, timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW)
            pid_str = (out.stdout or "").strip()
            if pid_str.isdigit():
                pid = pid_str
        except Exception:
            pass
        if pid:
            subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            return {"ok": True, "message": f"엔진을 종료했습니다. (PID {pid})"}
        if _engine_proc and _engine_proc.poll() is None:
            _engine_proc.terminate()
            return {"ok": True, "message": "엔진을 종료했습니다."}
        return {"ok": False, "message": "실행 중인 엔진을 찾을 수 없습니다."}
    except Exception as e:
        return {"ok": False, "message": f"엔진 종료 실패: {e}"}

# ── 파일 유틸 ──
SKIP_FILES = {"_분석리포트.md", "_report.md", "stock_config.json", "CLAUDE.md"}

def list_files():
    os.makedirs(BASE_DIR, exist_ok=True)
    files = [f for f in os.listdir(BASE_DIR)
             if (f.endswith(".json") or f.endswith(".md")) and f not in SKIP_FILES]
    # json 우선 정렬 (동일 제목 그룹 내)
    def sort_key(f):
        return (0 if f.endswith(".json") else 1, f)
    return sorted(files, key=sort_key)

def json_to_md(data):
    """프로젝트 JSON → 마크다운 본문 (스튜디오 포맷)"""
    lines = [f"# {data.get('title','')}", ""]
    if data.get("genre"):   lines += [f"**장르**: {data['genre']}", ""]
    if data.get("pov"):     lines += [f"**시점**: {data['pov']}", ""]
    if data.get("speech"):  lines += [f"**말투**: {data['speech']}", ""]
    if data.get("style"):   lines += [f"**문체**: {data['style']}", ""]
    if data.get("characters"):
        lines += ["## 등장인물", ""]
        for c in data["characters"]:
            if isinstance(c, dict):
                lines += [f"### {c.get('name','')}", c.get("desc", ""), ""]
            else:
                lines += [str(c), ""]
    if data.get("story_bible"):
        lines += ["## 세계관", "", data["story_bible"], ""]
    for i in range(1, 4):
        p = data.get(f"prompt{i}")
        if p:
            lines += [f"## 프롬프트 {i}", "", p, ""]
    for ch in data.get("chapters", []):
        lines += [f"## {ch.get('name','')}", "", ch.get("content", ""), ""]
    return "\n".join(lines)

def md_to_json(title, md_text):
    """마크다운 → 프로젝트 JSON (단순 파서: ## 장 제목 기준)"""
    data = {"title": title, "genre": "", "pov": "", "speech": "", "style": "",
            "characters": [], "story_bible": "", "prompt1": "", "prompt2": "", "prompt3": "",
            "chapters": []}
    cur_ch = None
    cur_sec = None
    for line in md_text.split("\n"):
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            sec = m.group(1).strip()
            cur_sec = sec
            if re.match(r"^\d+\s*장", sec) or "장" in sec:
                cur_ch = {"name": sec, "content": ""}
                data["chapters"].append(cur_ch)
            else:
                cur_ch = None
            continue
        if cur_ch is not None:
            cur_ch["content"] += line + "\n"
    return data

def sync_md_from_json(json_path):
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        md_path = os.path.splitext(json_path)[0] + ".md"
        with open(md_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json_to_md(data))
    except Exception:
        pass

def load_project(filename):
    """파일 로드. .md면 같은 이름의 .json이 있으면 json 우선, 없으면 md 파싱."""
    fname = os.path.basename(filename)
    path = os.path.join(BASE_DIR, fname)
    if not os.path.isfile(path):
        return None, "파일이 없습니다."
    json_path = os.path.splitext(path)[0] + ".json"
    if fname.endswith(".md") and os.path.isfile(json_path):
        path = json_path
        fname = os.path.basename(json_path)
    try:
        if path.endswith(".json"):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # 정규화
            data.setdefault("title", os.path.splitext(fname)[0])
            for k in ("genre", "pov", "speech", "style", "story_bible",
                      "prompt1", "prompt2", "prompt3"):
                data.setdefault(k, "")
            # characters 정규화: 구버전(텍스트 한 덩어리) → [{name, desc}] 리스트
            chars = data.get("characters", [])
            if isinstance(chars, str):
                conv = []
                for ln in chars.splitlines():
                    ln = ln.strip().lstrip("-•*").strip()
                    if not ln:
                        continue
                    m = re.match(r"^([^:：]{1,30})[:：]\s*(.+)$", ln)
                    if m:
                        conv.append({"name": m.group(1).strip(), "desc": m.group(2).strip()})
                    else:
                        conv.append({"name": "", "desc": ln})
                chars = conv
            data["characters"] = chars if isinstance(chars, list) else []
            data.setdefault("chapters", [])
            return data, None
        else:
            with open(path, "r", encoding="utf-8") as f:
                md = f.read()
            data = md_to_json(os.path.splitext(fname)[0], md)
            return data, None
    except Exception as e:
        return None, f"로드 실패: {e}"

def _norm_fix_item(item):
    """JSON 객체 하나를 {s,r,f} 로 정규화. 유효하지 않으면 None."""
    if not isinstance(item, dict):
        return None
    s = str(item.get("s") or item.get("원문") or item.get("sentence") or "").strip()
    f = str(item.get("f") or item.get("수정") or item.get("fix") or "").strip()
    r = str(item.get("r") or item.get("이유") or item.get("reason") or "").strip()
    return {"s": s, "r": r, "f": f} if s and f else None

def _recover_fix_objects(text):
    """잘린(truncated) JSON 배열에서도 완성된 {…} 객체들을 건져낸다. 성공 목록 또는 None."""
    objs, depth, start, in_str, esc = [], 0, -1, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': in_str = False
            continue
        if ch == '"': in_str = True
        elif ch == "{":
            if depth == 0: start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0:
                try:
                    objs.append(json.loads(text[start:i+1]))
                except Exception:
                    pass
    fixes = [fx for fx in (_norm_fix_item(o) for o in objs) if fx]
    return fixes if fixes else None

def parse_fixes(text):
    """AI 검수 응답에서 JSON 배열([{s,r,f}])을 추출. 실패 시 None.
    배열이 중간에 잘린 경우에도 완성된 객체만 회수해 복구한다."""
    if not text:
        return None
    t = text.strip()
    # 코드 펜스 제거
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```\s*$", "", t)
    # 첫 [ 부터 마지막 ] 까지
    a, b = t.find("["), t.rfind("]")
    if a >= 0 and b > a:
        try:
            arr = json.loads(t[a:b+1])
        except Exception:
            arr = None
        if isinstance(arr, list):
            fixes = [fx for fx in (_norm_fix_item(it) for it in arr) if fx]
            return fixes  # 빈 배열 = 수정 불필요
    # 전체 파싱 실패 → 잘린 배열에서 완성 객체 회수 시도
    recovered = _recover_fix_objects(t)
    return recovered

# ── HTTP 핸들러 ──
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # 로그 조용히

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        if p == "/":
            try:
                with open(os.path.join(BASE_DIR, "novel_app.html"), "rb") as f:
                    self._send(200, "text/html; charset=utf-8", f.read())
            except Exception as e:
                self._send(500, "text/plain; charset=utf-8", str(e).encode("utf-8"))
        elif p == "/files":
            self._json(200, {"files": list_files()})
        elif p == "/load":
            qs = urllib.parse.parse_qs(parsed.query)
            fname = qs.get("file", [""])[0]
            data, err = load_project(fname)
            if err:
                self._json(404, {"error": err})
            else:
                self._json(200, data)
        elif p == "/config":
            # api_key는 마스킹해서 반환
            cfg = json.loads(json.dumps(CONFIG))
            if cfg["amperite"].get("api_key"):
                cfg["amperite"]["api_key"] = "***"
            self._json(200, cfg)
        elif p == "/ollama_models":
            self._json(200, {"models": ollama_models()})
        elif p == "/test_connection":
            qs = urllib.parse.parse_qs(parsed.query)
            backend = qs.get("backend", [CONFIG.get("backend", "amperite")])[0]
            ok, msg = test_connection(backend)
            self._json(200 if ok else 502, {"ok": ok, "message": msg})
        elif p == "/engine_start":
            self._json(200, engine_start())
        elif p == "/engine_stop":
            self._json(200, engine_stop())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8") if length else ""
        try:
            data = json.loads(body) if body else {}
        except Exception:
            data = {}

        if p == "/ai":
            self.handle_ai(data)
        elif p == "/analyze_chapter":
            self.handle_analyze(data)
        elif p == "/save":
            self.handle_save(data)
        elif p == "/save_chapter":
            self.handle_save_chapter(data)
        elif p == "/save_report":
            self.handle_save_report(data)
        elif p == "/config":
            self.handle_config_post(data)
        else:
            self._json(404, {"error": "not found"})

    # ── 스튜디오: AI 이어쓰기/교정 ──
    def handle_ai(self, d):
        action = d.get("action", "continue")
        backend = d.get("backend", CONFIG.get("backend", "amperite"))
        model = d.get("model", "")
        novel = d.get("novel", {})
        chapter = d.get("chapter", "")
        context = d.get("context", "")
        instruction = d.get("instruction", "")

        bible = novel.get("story_bible", "")
        chars = novel.get("characters", [])
        if isinstance(chars, str):
            chars = [{"name": "", "desc": chars}] if chars.strip() else []
        # 체크박스로 선택된 인물만 AI 생성에 사용 (allowed_chars 비어있지 않으면 선택 인물 한정)
        allowed = [x.strip() for x in (d.get("allowed_chars") or [])
                   if isinstance(x, str) and x.strip()]
        allowed_set = set(allowed)
        char_lines = []
        for c in chars:
            if isinstance(c, dict):
                name = c.get("name", "").strip()
                if allowed and name not in allowed_set:
                    continue
                char_lines.append(f"- {name}: {c.get('desc','')}")
            elif isinstance(c, str) and c.strip():
                if allowed and c.strip() not in allowed_set:
                    continue
                char_lines.append(f"- {c.strip()}")
        char_text = "\n".join(char_lines)
        char_restriction = ""
        if allowed:
            char_restriction = (
                f"[출연 제한] 이번 생성에 출연할 수 있는 인물은 아래 명단에만 한정된다: "
                + ", ".join(allowed) +
                ". 명단에 없는 인물(다른 장의 인물 포함)은 절대 등장시키지 말고, 이름·대사·지문을 전혀 언급하지도 마라.\n"
            )

        # 시스템 프롬프트 = 화면의 프롬프트 슬롯(1/2/3) 텍스트만 사용. 내장 시스템 프롬프트 없음.
        system = instruction.strip()

        # 문체 참고 텍스트(사용자가 업로드한 책 등)가 있으면 문체 모방 지시 블록 생성
        style_ref = (d.get("style_ref", "") or "").strip()
        style_block = ""
        if style_ref:
            excerpt = style_ref[:6000]
            style_block = (
                f"[문체 참고 — 최우선 지시] 아래 참고 텍스트의 문체·말투·어휘감·문장 리듬을 그대로 본떠서 작성하라. "
                f"참고 텍스트의 내용·인물·사건은 복사하지 말고 문체만 참고하라. "
                f"참고 텍스트가 고전 문체(한문투·고전 백화·무협 어투 등)라면 출력도 반드시 같은 격식과 어휘를 사용하고, "
                f"현대 드라마·현대 소설의 구어체, 최신 유행 표현, 편한 말투를 절대 쓰지 마라. "
                f"아래 [작품 설정]의 문체·말투 항목이 참고 텍스트와 충돌하면 참고 텍스트의 문체를 우선하라.]\n"
                f"---\n{excerpt}\n---\n\n"
            )

        # 앞 장 컨텍스트 (previous chapter)
        prev_ctx = ""
        chapters = novel.get("chapters", [])
        m = re.search(r"(?:제\s*)?(\d+)\s*장", chapter or "")
        if m:
            idx = int(m.group(1)) - 1
            if 0 <= idx - 1 < len(chapters):
                prev = chapters[idx - 1]
                prev_ctx = f"\n[직전 장 '{prev.get('name','')}' 끝부분]\n...{prev.get('content','')[-600:]}\n"

        if action == "continue":
            after = d.get("context_after", "")
            if after.strip():
                flow = (
                    f"[지금 써야 할 장]\n{chapter}\n\n"
                    f"[커서 앞 본문 — 여기 이어서 써라]\n{context}\n\n"
                    f"[커서 뒤 본문 — 생성문 바로 뒤에 오는 기존 본문]\n{after}\n\n"
                    f"위 '커서 앞 본문'의 마지막 문장에 자연스럽게 이어지면서, 그 뒤에 '커서 뒤 본문'이 "
                    f"이어지도록 그 사이에 들어갈 새로운 본문만 생성하라. 앞뒤 기존 본문을 반복·요약하거나 "
                    f"수정하지 말고, 새로 쓸 본문만 출력하라."
                )
            else:
                flow = (
                    f"[지금 써야 할 장]\n{chapter}\n\n"
                    f"{context}\n\n위 설정을 반영하여 소설을 이어 써라. 본문만 출력하라."
                )
            prompt = (
                style_block + char_restriction +
                f"[작품 설정]\n제목: {novel.get('title','')}\n장르: {novel.get('genre','')}\n"
                f"시점: {novel.get('pov','')}\n말투: {novel.get('speech','')}\n문체: {novel.get('style','')}\n\n"
                f"[등장인물]\n{char_text}\n\n"
                f"[세계관/설정 노트]\n{bible}\n\n"
                f"{prev_ctx}"
                + flow
            )
            num_predict = 1500
            temperature = 0.72
        else:  # edit — context는 교정할 선택 구간
            키프레임 = ("키프레임" in (chapter or "") or "키프레임" in (context or "")[:50])
            style = novel.get("style", "")
            prompt = (
                style_block + char_restriction +
                f"[작품 설정]\n{novel.get('title','')} / {novel.get('genre','')}\n문체: {style}\n\n"
                f"[등장인물]\n{char_text}\n\n"
                f"{prev_ctx}"
                f"[원문]\n{context}\n\n"
                f"위 원문을 즉시 재묘사하라. 맞춤법·문장부호를 바로잡고, 어색하거나 돌려 말하는 표현과 "
                f"불필요한 반복을 정리하며, 문장이 매끄럽게 이어지도록 문장 구조까지 능동적으로 다듬어라. "
                f"시스템에 교정 지시사항이 있으면 반드시 우선 반영하라. "
                f"사건·내용·인물의 말투는 유지하되, 원문을 그대로 복사하지 말고 반드시 눈에 띄게 개선된 문장으로 다시 써라. "
                f"교정된 본문만 출력하고 부가 설명·주석·인용부호로 감싸지 마라."
            )
            num_predict = 900 if 키프레임 else 1500
            temperature = 0.72

        text, err = ai_generate(backend, model, system, prompt,
                               num_ctx=4096, num_predict=num_predict, temperature=temperature)
        if err:
            self._json(502, {"error": f"AI 호출 실패: {err}"})
        else:
            self._json(200, {"result": text})

    # ── 분석: 장 분석 ──
    def handle_analyze(self, d):
        backend = d.get("backend", CONFIG.get("backend", "amperite"))
        model = d.get("model", "")
        chapter_name = d.get("chapter", "")
        content = d.get("content", "")
        mode = d.get("mode", "정리")  # 정리 | 검수

        if mode == "검수":
            system = "너는 JSON 출력 머신이다. 사용자 메시지가 요구하는 JSON 배열 형식 외에는 어떤 문자도 출력하지 않는다. 마크다운·설명·인사말·주석 전부 금지."
            prompt = (
                f"다음 소설 장면을 검수하라. 챕터: {chapter_name}\n\n{content}\n\n"
                "수정이 필요한 문장만 골라 아래 JSON 배열로만 응답하라.\n"
                '[{"s":"원문 문장(본문에서 그대로 복사)","r":"수정 이유(한 줄)","f":"수정된 문장"}]\n'
                "규칙: 1) 최대 10건 2) s는 본문 문장을 있는 그대로 복사(앞뒤 공백 제외 동일) "
                "3) 수정이 불필요하면 [] 만 출력 "
                "4) 문장부호·오탈자·맞춤법·비문·중복 표현·개연성 문제만 지적 "
                "5) r(이유)은 30자 이내로 짧게 6) 응답은 JSON 배열만 출력하고 다른 텍스트는 금지."
            )
        else:
            system = "너는 소설 분석 도우미다. 간결한 마크다운으로 정리한다."
            prompt = (
                f"다음 소설 장을 분석하라. 챕터: {chapter_name}\n\n{content}\n\n"
                "마크다운으로: 1) 한 줄 요약 2) 사건 나열 3) 등장인물별 역할 4) 복선/단서 5) 다음 장을 위한 포인트"
            )

        fixes = None
        text, err = ai_generate(backend, model, system, prompt,
                               num_ctx=8192, num_predict=500 if mode == "검수" else 1200, temperature=0.25)
        if err:
            self._json(502, {"error": f"분석 실패: {err}"})
            return
        if mode == "검수":
            fixes = parse_fixes(text)
            if fixes is None:
                # JSON 파싱 실패 → 1회 재시도
                retry_prompt = (
                    prompt + "\n\n[재시도] 네 이전 응답은 JSON이 아니었다. 이번에는 오직 JSON 배열만 출력하라. "
                    "첫 글자는 [ 마지막 글자는 ]. 예: [{\"s\":\"원문\",\"r\":\"이유\",\"f\":\"수정\"}] 또는 [] 만."
                )
                text2, err2 = ai_generate(backend, model, system, retry_prompt,
                                          num_ctx=8192, num_predict=500, temperature=0.2)
                if not err2:
                    fixes2 = parse_fixes(text2)
                    if fixes2 is not None:
                        text, fixes = text2, fixes2
        self._json(200, {"result": text, "fixes": fixes if mode == "검수" else None})

    # ── 저장: 스튜디오 ──
    def handle_save(self, d):
        fname = os.path.basename(d.get("filename", ""))
        if not fname:
            self._json(400, {"error": "filename 없음"})
            return
        path = os.path.join(BASE_DIR, fname)
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(d.get("novel", {}), f, ensure_ascii=False, indent=2)
            sync_md_from_json(path)
            self._json(200, {"ok": True, "message": f"저장됨: {fname} (+.md)"})
        except Exception as e:
            self._json(500, {"error": f"저장 실패: {e}"})

    # ── 저장: 분석 (장 교체) ──
    def handle_save_chapter(self, d):
        fname = os.path.basename(d.get("filename", ""))
        chapter = d.get("chapter", "")
        content = d.get("content", "")
        if not fname or not chapter:
            self._json(400, {"error": "filename/chapter 없음"})
            return
        json_path = os.path.join(BASE_DIR, os.path.splitext(fname)[0] + ".json")
        md_path = os.path.join(BASE_DIR, os.path.splitext(fname)[0] + ".md")
        try:
            if os.path.isfile(json_path):
                with open(json_path, "r", encoding="utf-8") as f:
                    novel = json.load(f)
                found = False
                for ch in novel.get("chapters", []):
                    if ch.get("name", "") == chapter:
                        ch["content"] = content
                        found = True
                        break
                if not found:
                    novel.setdefault("chapters", []).append({"name": chapter, "content": content})
                with open(json_path, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(novel, f, ensure_ascii=False, indent=2)
                with open(md_path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(json_to_md(novel))
            elif os.path.isfile(md_path):
                with open(md_path, "r", encoding="utf-8") as f:
                    md = f.read()
                # "## 챕터명" 다음 본문 교체
                pattern = re.compile(r"(##\s+" + re.escape(chapter) + r"\s*\n)(.*?)(?=\n##\s|\Z)", re.DOTALL)
                if pattern.search(md):
                    md = pattern.sub(lambda m: m.group(1) + content + "\n", md)
                else:
                    md += f"\n## {chapter}\n\n{content}\n"
                with open(md_path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(md)
            else:
                self._json(404, {"error": "대상 파일을 찾을 수 없습니다."})
                return
            self._json(200, {"ok": True, "message": f"'{chapter}' 저장됨"})
        except Exception as e:
            self._json(500, {"error": f"저장 실패: {e}"})

    # ── 저장: 분석 리포트 ──
    def handle_save_report(self, d):
        fname = os.path.basename(d.get("filename", ""))
        report = d.get("report", "")
        if not fname:
            self._json(400, {"error": "filename 없음"})
            return
        base = os.path.splitext(fname)[0]
        path = os.path.join(BASE_DIR, base + "_분석리포트.md")
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(report)
            self._json(200, {"ok": True, "message": f"리포트 저장됨: {os.path.basename(path)}"})
        except Exception as e:
            self._json(500, {"error": f"리포트 저장 실패: {e}"})

    # ── 설정 저장 ──
    def handle_config_post(self, d):
        global CONFIG
        try:
            if "backend" in d:
                CONFIG["backend"] = d["backend"]
            if "amperite" in d:
                for k in ("base_url", "model", "api_key"):
                    v = d["amperite"].get(k)
                    if v is not None and v != "***":
                        CONFIG["amperite"][k] = v
            if "ollama" in d:
                for k in ("base_url", "default_model", "engine_path", "model_path"):
                    v = d["ollama"].get(k)
                    if v is not None:
                        CONFIG["ollama"][k] = v
            save_config(CONFIG)
            self._json(200, {"ok": True, "message": "설정이 저장되었습니다."})
        except Exception as e:
            self._json(500, {"error": f"설정 저장 실패: {e}"})

def find_free_port(start):
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start

def main():
    port = find_free_port(PORT)
    server = HTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"[통합 소설 스튜디오] 서버 시작: {url}")
    print(f"백엔드: {CONFIG.get('backend')} / 작업 폴더: {BASE_DIR}")
    if os.environ.get("NO_OPEN") != "1":
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n서버 종료.")

if __name__ == "__main__":
    main()