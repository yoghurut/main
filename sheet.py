import http.server
import socketserver
import json
import os
from urllib.parse import urlparse

PORT = 8080
DATA_FILE = "account_book_data.json"

HTML_PAGE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>가계부</title>
<style>
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Malgun Gothic", sans-serif; }
  body { margin: 0; padding: 12px; background: #f1f5f9; color: #0f172a; }
  .top-container { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
  .card { background: #fff; border-radius: 12px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
  .left-panel { flex: 1; min-width: 260px; display: flex; flex-direction: column; justify-content: space-between; }
  .right-panel { flex: 1.3; min-width: 300px; }
  .today-label { font-size: 13px; color: #64748b; }
  .today-date { font-size: 20px; font-weight: bold; margin: 4px 0 16px; }
  .summary-box { border-top: 1px solid #e2e8f0; padding-top: 12px; }
  .summary-row { display: flex; justify-content: space-between; margin: 8px 0; font-size: 15px; }
  .inc { color: #2563eb; font-weight: bold; }
  .exp { color: #dc2626; font-weight: bold; }
  .bal { color: #059669; font-weight: bold; font-size: 18px; }
  
  /* 달력 스타일 */
  .cal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
  .cal-header button { background: #e2e8f0; border: none; padding: 6px 12px; border-radius: 6px; font-weight: bold; cursor: pointer; }
  .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; text-align: center; }
  .cal-day-name { font-size: 12px; font-weight: bold; color: #64748b; padding: 4px 0; }
  .cal-cell { padding: 8px 2px; border-radius: 8px; border: 1px solid #e2e8f0; background: #fff; cursor: pointer; font-size: 14px; position: relative; }
  .cal-cell.selected { background: #2563eb; color: #fff; font-weight: bold; border-color: #2563eb; }
  .cal-cell.has-data::after { content: "•"; display: block; font-size: 12px; line-height: 6px; color: #16a34a; }
  .cal-cell.selected.has-data::after { color: #fff; }
  .sun { color: #dc2626; } .sat { color: #2563eb; }

  /* 하단 시트 스타일 */
  .input-group { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; background: #f8fafc; padding: 10px; border-radius: 8px; }
  select, input { padding: 8px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; }
  input[type="text"] { flex: 1; min-width: 120px; }
  input[type="number"] { width: 110px; }
  .btn-add { background: #2563eb; color: #fff; border: none; padding: 8px 16px; border-radius: 6px; font-weight: bold; cursor: pointer; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { padding: 10px 8px; border-bottom: 1px solid #e2e8f0; text-align: left; }
  th { background: #f8fafc; color: #475569; }
  .btn-del { background: #fee2e2; color: #dc2626; border: none; padding: 4px 8px; border-radius: 4px; cursor: pointer; }
</style>
</head>
<body>

<div class="top-container">
  <!-- 상단 좌측: 오늘 날짜 & 월별 요약 -->
  <div class="card left-panel">
    <div>
      <div class="today-label">오늘 날짜</div>
      <div class="today-date" id="todayDisplay"></div>
    </div>
    <div class="summary-box">
      <div style="font-weight:bold; margin-bottom:8px;" id="monthSummaryTitle"></div>
      <div class="summary-row"><span>총 수입</span><span class="inc" id="monthInc">0 원</span></div>
      <div class="summary-row"><span>총 지출</span><span class="exp" id="monthExp">0 원</span></div>
      <div class="summary-row" style="border-top:1px dashed #cbd5e1; padding-top:8px;">
        <span>월 잔액</span><span class="bal" id="monthBal">0 원</span>
      </div>
    </div>
  </div>

  <!-- 상단 우측: 달력 -->
  <div class="card right-panel">
    <div class="cal-header">
      <button onclick="changeMonth(-1)">◀ 이전</button>
      <strong id="calMonthLabel" style="font-size:16px;"></strong>
      <div>
        <button onclick="goToday()" style="background:#dbeafe; color:#1d4ed8;">오늘</button>
        <button onclick="changeMonth(1)">다음 ▶</button>
      </div>
    </div>
    <div class="cal-grid" id="calGrid"></div>
  </div>
</div>

<!-- 하단: 날짜별 입력 및 시트 -->
<div class="card">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
    <strong style="font-size:16px;" id="selectedDateTitle"></strong>
    <span style="font-size:13px; color:#475569;" id="daySummary"></span>
  </div>

  <div class="input-group">
    <select id="typeSelect" onchange="updateCategories()">
      <option value="지출">지출</option>
      <option value="수입">수입</option>
    </select>
    <select id="catSelect"></select>
    <input type="text" id="descInput" placeholder="상세 내용 입력">
    <input type="number" id="amountInput" placeholder="금액(원)">
    <button class="btn-add" onclick="addRecord()">+ 추가</button>
  </div>

  <table>
    <thead>
      <tr><th>구분</th><th>분류</th><th>내용</th><th>금액</th><th>삭제</th></tr>
    </thead>
    <tbody id="sheetBody"></tbody>
  </table>
</div>

<script>
let allData = {};
const today = new Date();
let curYear = today.getFullYear();
let curMonth = today.getMonth() + 1;
let selectedDate = formatDate(today);

function formatDate(d) {
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
}

function updateCategories() {
  const t = document.getElementById('typeSelect').value;
  const cat = document.getElementById('catSelect');
  const list = t === '지출' 
    ? ['식비', '교통/차량', '쇼핑', '생활/마트', '문화/여가', '의료/건강', '공과금', '기타']
    : ['급여', '부수입', '용돈', '금융/투자', '기타수입'];
  cat.innerHTML = list.map(c => `<option value="${c}">${c}</option>`).join('');
}

async function loadData() {
  const res = await fetch('/api/data');
  allData = await res.json();
  renderAll();
}

async function saveData() {
  await fetch('/api/data', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(allData)
  });
}

function renderAll() {
  const daysKr = ['일','월','화','수','목','금','토'];
  document.getElementById('todayDisplay').innerText = 
    `${today.getFullYear()}년 ${today.getMonth()+1}월 ${today.getDate()}일 (${daysKr[today.getDay()]})`;

  // 월 요약
  const prefix = `${curYear}-${String(curMonth).padStart(2,'0')}`;
  let mInc = 0, mExp = 0;
  for (const [k, items] of Object.entries(allData)) {
    if (k.startsWith(prefix)) {
      items.forEach(i => i.type === '수입' ? mInc += i.amount : mExp += i.amount);
    }
  }
  document.getElementById('monthSummaryTitle').innerText = `${curYear}년 ${curMonth}월 요약`;
  document.getElementById('monthInc').innerText = `+ ${mInc.toLocaleString()} 원`;
  document.getElementById('monthExp').innerText = `- ${mExp.toLocaleString()} 원`;
  const balEl = document.getElementById('monthBal');
  balEl.innerText = `${(mInc - mExp).toLocaleString()} 원`;
  balEl.style.color = (mInc - mExp) >= 0 ? '#059669' : '#dc2626';

  // 달력
  document.getElementById('calMonthLabel').innerText = `${curYear}년 ${curMonth}월`;
  const grid = document.getElementById('calGrid');
  grid.innerHTML = ['일','월','화','수','목','금','토'].map((d, idx) => 
    `<div class="cal-day-name ${idx===0?'sun':idx===6?'sat':''}">${d}</div>`).join('');

  const firstDay = new Date(curYear, curMonth - 1, 1).getDay();
  const lastDate = new Date(curYear, curMonth, 0).getDate();

  for (let i = 0; i < firstDay; i++) grid.innerHTML += `<div></div>`;
  for (let d = 1; d <= lastDate; d++) {
    const dStr = `${curYear}-${String(curMonth).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
    const hasData = allData[dStr] && allData[dStr].length > 0;
    const isSel = dStr === selectedDate;
    const dow = (firstDay + d - 1) % 7;
    const colorCls = !isSel ? (dow===0?'sun':dow===6?'sat':'') : '';
    grid.innerHTML += `<div class="cal-cell ${isSel?'selected':''} ${hasData?'has-data':''} ${colorCls}" onclick="selectDate('${dStr}')">${d}</div>`;
  }

  // 하단 시트
  document.getElementById('selectedDateTitle').innerText = `📅 ${selectedDate} 내역 시트`;
  const items = allData[selectedDate] || [];
  let dInc = 0, dExp = 0;
  const tbody = document.getElementById('sheetBody');
  tbody.innerHTML = items.map((item, idx) => {
    item.type === '수입' ? dInc += item.amount : dExp += item.amount;
    const cls = item.type === '수입' ? 'inc' : 'exp';
    return `<tr>
      <td class="${cls}">${item.type}</td>
      <td>${item.category}</td>
      <td>${item.desc}</td>
      <td class="${cls}">${item.amount.toLocaleString()}원</td>
      <td><button class="btn-del" onclick="delRecord(${idx})">삭제</button></td>
    </tr>`;
  }).join('');
  document.getElementById('daySummary').innerText = `당일 수입: ${dInc.toLocaleString()}원 | 지출: ${dExp.toLocaleString()}원`;
}

function selectDate(dStr) { selectedDate = dStr; renderAll(); }
function changeMonth(delta) {
  curMonth += delta;
  if (curMonth > 12) { curMonth = 1; curYear++; }
  if (curMonth < 1) { curMonth = 12; curYear--; }
  renderAll();
}
function goToday() { curYear = today.getFullYear(); curMonth = today.getMonth() + 1; selectedDate = formatDate(today); renderAll(); }

async function addRecord() {
  const type = document.getElementById('typeSelect').value;
  const category = document.getElementById('catSelect').value;
  const desc = document.getElementById('descInput').value.trim() || category;
  const amount = parseInt(document.getElementById('amountInput').value);
  if (!amount || amount <= 0) return alert('금액을 올바르게 입력하세요.');

  if (!allData[selectedDate]) allData[selectedDate] = [];
  allData[selectedDate].push({ type, category, desc, amount });
  document.getElementById('descInput').value = '';
  document.getElementById('amountInput').value = '';
  await saveData();
  renderAll();
}

async function delRecord(idx) {
  allData[selectedDate].splice(idx, 1);
  if (allData[selectedDate].length === 0) delete allData[selectedDate];
  await saveData();
  renderAll();
}

updateCategories();
loadData();
</script>
</body>
</html>
"""

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlparse(self.path).path == "/api/data":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.wfile.write(f.read().encode("utf-8"))
            else:
                self.wfile.write(b"{}")
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        if urlparse(self.path).path == "/api/data":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                f.write(body)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"가계부 서버가 시작되었습니다! 브라우저에서 http://localhost:{PORT} 로 접속하세요.")
    httpd.serve_forever()
