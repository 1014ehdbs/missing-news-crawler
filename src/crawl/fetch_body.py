# 3단계: 기사 본문 수집
# 테스트: python fetch_body.py 30      (30건만 시도해서 성공률 확인)
# 전체:   python fetch_body.py         (news.csv 전체)
# 결과:   news_body.csv  (중간중간 자동 저장)
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import trafilatura
from googlenewsdecoder import gnewsdecoder

WORKERS = 4  # 동시에 처리할 기사 수 (너무 늘리면 구글이 차단할 수 있음)

df = pd.read_csv("news.csv")
if len(sys.argv) > 1:
    df = df.sample(int(sys.argv[1]), random_state=0)
print(f"{len(df)}건 본문 수집 시작")


def get_body(link):
    # 1) 구글 뉴스 변환 링크 -> 실제 기사 주소
    try:
        r = gnewsdecoder(link, interval=1)
        url = r.get("decoded_url") if r.get("status") else None
    except Exception:
        url = None
    if not url:
        return None, None, "주소변환실패"
    # 2) 기사 페이지에서 본문만 추출
    try:
        html = trafilatura.fetch_url(url)
        body = trafilatura.extract(html) if html else None
    except Exception:
        body = None
    if not body or len(body) < 100:
        return url, None, "본문추출실패"
    return url, body, "성공"


rows = []
with ThreadPoolExecutor(WORKERS) as ex:
    futures = {ex.submit(get_body, row.link): row for row in df.itertuples()}
    for n, fut in enumerate(as_completed(futures), 1):
        row = futures[fut]
        url, body, status = fut.result()
        rows.append({**row._asdict(), "url": url, "body": body, "status": status})
        if n % 20 == 0 or n == len(df):
            out = pd.DataFrame(rows).drop(columns=["Index"])
            out.to_csv("news_body.csv", index=False, encoding="utf-8-sig")
            ok = (out["status"] == "성공").sum()
            print(f"{n}/{len(df)} 처리, 본문 성공 {ok}건 ({ok / n:.0%})")

print("\n상태별 건수:")
print(pd.DataFrame(rows)["status"].value_counts())
print("news_body.csv 저장 완료")
