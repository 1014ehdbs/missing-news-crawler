# 본문 수집 재시도: 주소변환실패 + 아직 시도하지 않은 기사만 "천천히" 다시 수집
# 실행: nohup python -u retry_body.py > retry.log 2>&1 &
# 결과는 news_body.csv에 합쳐서 저장됩니다 (기존 성공 결과는 그대로 유지)
import os
import time

import pandas as pd
import trafilatura
from googlenewsdecoder import gnewsdecoder

SLEEP = 3           # 기사 하나 처리 후 쉬는 시간(초)
FAIL_LIMIT = 15     # 연속으로 이만큼 주소변환에 실패하면 차단된 것으로 보고 쉼
COOLDOWN = 300      # 차단 의심 시 쉬는 시간(초) = 5분

news = pd.read_csv("news.csv")
body = pd.read_csv("news_body.csv")
keep = body[body["status"] != "주소변환실패"]           # 성공 / 본문추출실패는 유지
done_titles = set(keep["title"])
todo = news[~news["title"].isin(done_titles)].reset_index(drop=True)
print(f"유지 {len(keep)}건 (성공 {(keep['status'] == '성공').sum()}건), 다시 시도할 기사 {len(todo)}건")


def get_body(link):
    try:
        r = gnewsdecoder(link, interval=2)
        url = r.get("decoded_url") if r.get("status") else None
    except Exception:
        url = None
    if not url:
        return None, None, "주소변환실패"
    try:
        html = trafilatura.fetch_url(url)
        text = trafilatura.extract(html) if html else None
    except Exception:
        text = None
    if not text or len(text) < 100:
        return url, None, "본문추출실패"
    return url, text, "성공"


def save(new_rows):
    out = pd.concat([keep, pd.DataFrame(new_rows)], ignore_index=True)
    out.to_csv("news_body.tmp.csv", index=False, encoding="utf-8-sig")
    os.replace("news_body.tmp.csv", "news_body.csv")   # 저장 중 끊겨도 파일이 깨지지 않게
    return out


rows, fails = [], 0
for n, row in enumerate(todo.itertuples(index=False), 1):
    url, text, status = get_body(row.link)
    rows.append({**row._asdict(), "url": url, "body": text, "status": status})
    fails = fails + 1 if status == "주소변환실패" else 0
    if n % 20 == 0 or n == len(todo):
        out = save(rows)
        new_ok = sum(r["status"] == "성공" for r in rows)
        print(f"{n}/{len(todo)} 재시도, 새로 성공 {new_ok}건 / 전체 성공 {(out['status'] == '성공').sum()}건")
    if fails >= FAIL_LIMIT:
        print(f"연속 {fails}건 실패 -> 구글 차단 의심, {COOLDOWN // 60}분 쉼")
        save(rows)
        time.sleep(COOLDOWN)
        fails = 0
    time.sleep(SLEEP)

out = save(rows)
print("\n상태별 건수:")
print(out["status"].value_counts())
print("news_body.csv 저장 완료")
