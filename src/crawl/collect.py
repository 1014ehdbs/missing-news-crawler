# 1단계: 구글 뉴스 RSS로 실종 관련 기사 수집
# 실행: python collect.py   ->  news.csv 생성
import time
import urllib.parse

import feedparser
import pandas as pd

KEYWORDS = ["실종", "실종자 발견", "실종 수색", "실종 신고", "치매 노인 실종", "실종 아동"]
# 월 단위로 나눠서 검색해야 기사가 많이 모입니다 (한 번 검색에 최대 약 100건)
MONTHS = pd.date_range("2025-01-01", "2026-12-01", freq="MS")

rows = []
for kw in KEYWORDS:
    for i in range(len(MONTHS) - 1):
        a = MONTHS[i].strftime("%Y-%m-%d")
        b = MONTHS[i + 1].strftime("%Y-%m-%d")
        q = urllib.parse.quote(f"{kw} after:{a} before:{b}")
        url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
        try:
            feed = feedparser.parse(url)
        except Exception as e:
            print("오류", kw, a, e)
            continue
        for e in feed.entries:
            title = e.title.rsplit(" - ", 1)[0]  # 제목 끝의 " - 언론사" 제거
            rows.append({
                "keyword": kw,
                "title": title,
                "published": e.get("published", ""),
                "source": e.get("source", {}).get("title", ""),
                "link": e.link,
            })
        print(f"{kw} {a[:7]}: {len(feed.entries)}건 (누적 {len(rows)})")
        time.sleep(1)  # 너무 빠르게 요청하면 차단될 수 있음

df = pd.DataFrame(rows).drop_duplicates("title").reset_index(drop=True)
df.to_csv("news.csv", index=False, encoding="utf-8-sig")
print(f"\n중복 제거 후 {len(df)}건 -> news.csv 저장 완료")
