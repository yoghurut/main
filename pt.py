import sys
import linecache
from datetime import datetime
import requests
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill

def run_automation():
    print("🚀 1단계: 웹 API에서 실시간 데이터 수집 중...")
    host = ".".join(["api", "coingecko", "com"])
    path = "/".join(["api", "v3", "simple", "price"])
    url = f"https://{host}/{path}"
    
    params = {
        "ids": "bitcoin,ethereum,ripple,solana",
        "vs_currencies": "krw",
        "include_24hr_change": "true"
    }
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    raw_data = response.json()

    print("📊 2단계: pandas로 데이터 가공 및 표 정리 중...")
    rows = []
    for coin, info in raw_data.items():
        rows.append({
            "종목명": coin.upper(),
            "현재가(KRW)": info["krw"],
            "24시간 변동률(%)": round(info["krw_24h_change"], 2)
        })
    
    df = pd.DataFrame(rows)
    
    today_str = datetime.now().strftime("%Y-%m-%d")
    file_name = f"market_report_{today_str}.xlsx"
    df.to_excel(file_name, index=False)

    print("🎨 3단계: openpyxl로 엑셀 서식 꾸미기 및 저장 중...")
    wb = openpyxl.load_workbook(file_name)
    ws = wb.active
    ws.title = "일일시세보고"

    header_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    header_font = Font(bold=True)
    
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    last_row = ws.max_row + 2
    ws[f"A{last_row}"] = f"생성 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    wb.save(file_name)

    print("\n" + "=" * 45)
    print(f"📢 [{today_str} 일일 시세 보고서]")
    print("=" * 45)
    print(df.to_string(index=False))
    print("-" * 45)
    print(f"💾 엑셀 파일 저장 완료: {file_name}")
    print("=" * 45)

# --- 학습용 한 줄씩 실행 및 입출력 추적기 ---
prev_locals = {}

def show_changed_vars(current_locals):
    global prev_locals
    changed = {}
    for k, v in current_locals.items():
        if k not in prev_locals:
            changed[k] = v
        else:
            try:
                # DataFrame처럼 단순 비교(==)가 안 되는 객체 예외 처리
                if prev_locals[k] != v:
                    changed[k] = v
            except Exception:
                if prev_locals[k] is not v:
                    changed[k] = v

    if changed:
        print("   📤 [결과/변수 변화]")
        for k, v in changed.items():
            # 표(DataFrame)나 딕셔너리도 읽기 좋게 줄바꿈하여 출력
            val_str = str(v)
            if "\n" in val_str:
                print(f"      • {k} =\n{val_str}")
            else:
                print(f"      • {k} = {val_str}")
    prev_locals = current_locals.copy()

def trace_step_by_step(frame, event, arg):
    if frame.f_code.co_name == "run_automation":
        if event == "line":
            # 1. 직전 줄이 실행되면서 바뀐 변수 값 먼저 표시
            show_changed_vars(dict(frame.f_locals))
            
            # 2. 이번에 실행할 코드 줄 표시
            lineno = frame.f_lineno
            code_line = linecache.getline(__file__, lineno).strip()
            print(f"\n▶ [{lineno}번째 줄] {code_line}")
            
            # 3. 엔터 입력 대기 (q 입력 시 중단)
            cmd = input("   ⏎ 엔터를 누르면 이 줄을 실행합니다 (종료: q) > ")
            if cmd.strip().lower() == "q":
                sys.exit("학습을 종료합니다.")
                
        elif event == "return":
            # 함수가 끝나기 직전 마지막 줄의 결과도 표시
            show_changed_vars(dict(frame.f_locals))
            
    return trace_step_by_step

if __name__ == "__main__":
    print("=== 🎓 파이썬 한 줄씩 코드 학습 모드 시작 ===")
    sys.settrace(trace_step_by_step)
    run_automation()
    sys.settrace(None)
    print("\n=== 🎉 모든 코드 실행 및 학습 완료 ===")
