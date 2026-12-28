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

if __name__ == "__main__":
    run_automation()
