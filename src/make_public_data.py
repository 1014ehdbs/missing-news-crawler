# 5단계: 공개용 데이터 만들기
# 실행: 저장소 맨 위 폴더에서  python src/make_public_data.py
# 입력: data/raw/ 의 news.csv, result*.csv   결과: data/public/*.csv
#
# 기사 제목·본문·요약·링크·언론사는 빼고, LLM이 고른 분류 값만 남깁니다.
# 표기가 흔들린 값(한자·중국어 섞임, 시·군 이름 등)은 아래 규칙으로 통일합니다.
# 뜻이 분명하지 않은 값은 추측하지 않고 "해석불가"로 둡니다.
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "public"

RUNS = {  # 이름: (파일, 무엇을 보고 분류했는지)
    "제목_7B": "result.csv",
    "제목_14B": "result_14b.csv",
    "본문_7B": "result_body.csv",
    "본문_14B": "result_body_14b.csv",
}
FIELDS = ["관련여부", "지역", "연령대", "실종자유형", "결과"]
UNKNOWN = "미상"       # 모델이 null로 답했거나 값이 없음
UNCLEAR = "해석불가"   # 답은 했지만 정해진 항목으로 볼 수 없음
MULTI = "복수"         # 두 개 이상을 답함

SIDO = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기",
        "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
LONG = {"충청북도": "충북", "충청남도": "충남", "전라북도": "전북", "전라남도": "전남",
        "경상북도": "경북", "경상남도": "경남", "강원도": "강원", "제주도": "제주", "경기도": "경기"}
# 시·군 이름 -> 시·도. 두 곳에 있는 이름(예: 고성)은 넣지 않습니다.
CITY = {
    "경기": "안양 안양시 광명 남양주 가평 가평군 포천 파주 고양 고양시 김포 용인 양주 과천 수원 성남 화성 평택 시흥 안산 부천 의정부 이천 여주 양평 연천 하남 구리 오산 군포 의왕 안성 동두천",
    "강원": "영월 양양 동해 춘천 원주 강릉 속초 삼척 태백 홍천 횡성 평창 정선 철원 화천 양구 인제",
    "충북": "청주 충주 제천 보은 옥천 영동 증평 진천 괴산 음성 단양",
    "충남": "당진 태안 서산 부여 공주 천안 아산 보령 논산 계룡 금산 서천 청양 홍성 예산",
    "전북": "전주 군산 익산 정읍 남원 김제 완주 진안 무주 장수 임실 순창 고창 부안",
    "전남": "여수 신안 해남 광양 나주 목포 순천 담양 곡성 구례 고흥 보성 화순 장흥 강진 영암 무안 함평 영광 장성 완도 진도",
    "경북": "포항 김천 울릉 울릉도 상주 영주 울진 예천 경주 안동 구미 영천 문경 경산 의성 청송 영양 영덕 청도 고령 성주 칠곡 봉화",
    "경남": "산청 마산 창원 진주 통영 사천 김해 밀양 거제 양산 의령 함안 창녕 남해 하동 함양 거창 합천",
    "서울": "강동구 마포구 강북구",
    "인천": "남동구 강화 미추홀구",
    "부산": "수영구",
    "대구": "달서구",
}
CITY = {c: s for s, cs in CITY.items() for c in cs.split()}
ABROAD = set("""네팔 일본 태국 베트남 미국 캄보디아 홍콩 캘리포니아 알래스카 발리 미얀마 블루마운틴 LA
호주 텍사스 페루 교토 런던 도쿄 테네시 상파울루 하와이 멕시코 두바이 워싱턴 북한 애리조나 애리조나주 홋카이도
브라질 중국 푸꾸옥 영국 대만 슬로베니아 빅토리아주 빅토리아 이란 오사카 오스트리아 시날로아 뉴멕시코 외국 해외
유럽 悉尼 岩手 플로리다 우크라이나 모잠비크 인도 모로코""".split()) | {"캄보디아 시아누크빌", "대만 해역", "가자 지구", "중국 충칭", "태국-미얀마 국경", "태국, 미얀마"}


def clean(v):
    v = "" if pd.isna(v) else str(v).strip()
    return "" if v.lower() in ("null", "none", "nan") else v


def parts(v):
    """['경기', '경남'] / 경기, 경남 / 광주·전남 처럼 여러 개를 답한 값을 나눔"""
    return sorted({p.strip(" '\"") for p in re.split(r"[,·]", v.strip("[]")) if p.strip(" '\"")})


def region(v):
    if not v:
        return UNKNOWN
    if v in ABROAD:
        return "해외"

    def one(p):
        return p if p in SIDO else LONG.get(p) or CITY.get(p) or CITY.get(re.sub("[시군]$", "", p)) or UNCLEAR
    got = {one(p) for p in parts(v)}
    if UNCLEAR in got:
        return UNCLEAR
    return got.pop() if len(got) == 1 else MULTI


def age(v):
    if not v:
        return UNKNOWN
    fix = {"아동": "아동", "10대": "10대", "청소년": "10대", "20~50대": "20~50대", "20대": "20~50대",
           "30대": "20~50대", "40대": "20~50대", "50대": "20~50대", "60대 이상": "60대 이상", "70대": "60대 이상"}
    got = {fix.get(p, UNCLEAR) for p in parts(v)}
    if UNCLEAR in got:
        return UNCLEAR
    return got.pop() if len(got) == 1 else MULTI


def kind(v):
    if not v:
        return UNKNOWN
    fix = {"아동": "아동", "실종아동": "아동", "장기 실종 아동": "아동", "위기아동": "아동",
           "치매노인": "치매노인", "치마노인": "치매노인", "치매환자": "치매노인",
           "장애인": "장애인", "지적장애인": "장애인", "일반성인": "일반성인", "성인": "일반성인", "기타": "기타"}
    if v.startswith("외국인") or v in ("반려동물", "반려견", "고양이"):
        return "기타"
    got = {fix.get(p, UNCLEAR) for p in parts(v)}
    if UNCLEAR in got:
        return UNCLEAR
    return got.pop() if len(got) == 1 else MULTI


def outcome(v):
    if not v:
        return UNKNOWN
    fix = {"수색중": "수색중", "수색中": "수색중", "搜索中": "수색중", "수搜索中": "수색중",
           "사망발견": "사망발견", "불명": "불명", "불明": "불명", "不明": "불명", "不明确": "불명", "不详": "불명",
           "생존발견": "생존발견", "生存发现": "생존발견", "生还发现": "생존발견", "生还": "생존발견", "生者发现": "생존발견"}
    if re.fullmatch(r"(사망|死亡)(发现|发见|发現|발现)", v):
        return "사망발견"
    return fix.get(v, UNCLEAR)   # 生前发现, 生亡发现 등은 생존/사망이 불분명해서 해석불가


def related(v):
    return {"True": "예", "False": "아니오"}.get(v, UNKNOWN)


RULES = dict(zip(FIELDS, [related, region, age, kind, outcome]))


def load(path, ids):
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    # 7B는 가끔 "결과"를 한자가 섞인 "결果"로 써서 열이 둘로 나뉨 -> 하나로 합침
    if "결\u679c" in df.columns:
        df["결과"] = df["결과"].where(df["결과"] != "", df["결\u679c"])
    out = pd.DataFrame({"id": df["title"].map(ids)})
    for f in FIELDS:
        raw = df[f].map(clean)
        out[f] = raw.map(RULES[f])
        odd = raw[out[f] == UNCLEAR].value_counts()
        if len(odd):
            print(f"  [{path.name}] {f} 해석불가 {odd.sum()}건: {odd.to_dict()}")
    return out


OUT.mkdir(parents=True, exist_ok=True)
news = pd.read_csv(RAW / "news.csv", dtype=str, encoding="utf-8-sig")
news["id"] = range(1, len(news) + 1)
ids = dict(zip(news["title"], news["id"]))
labels = news[["id", "keyword"]].rename(columns={"keyword": "검색어"})
labels.insert(1, "보도월", pd.to_datetime(news["published"], format="%a, %d %b %Y %H:%M:%S GMT").dt.strftime("%Y-%m"))

runs = {name: load(RAW / f, ids) for name, f in RUNS.items()}
for name, r in runs.items():
    labels = labels.merge(r.rename(columns={f: f"{name}_{f}" for f in FIELDS}), on="id", how="left", validate="1:1")
labels.to_csv(OUT / "labels.csv", index=False, encoding="utf-8-sig")

# 집계표: "관련여부 = 예" 인 기사만 셈
rows = []
for name in RUNS:
    rel = labels[labels[f"{name}_관련여부"] == "예"]
    for f in FIELDS[1:]:
        for value, n in rel[f"{name}_{f}"].value_counts().items():
            rows.append([name, f, value, n, round(n / len(rel) * 100, 1)])
    for month, n in rel["보도월"].value_counts().sort_index().items():
        rows.append([name, "보도월", month, n, round(n / len(rel) * 100, 1)])
pd.DataFrame(rows, columns=["분류방식", "항목", "값", "기사수", "비율(%)"]).to_csv(
    OUT / "summary.csv", index=False, encoding="utf-8-sig")

# 7B와 14B의 답이 같은 비율 (정확도가 아니라 일치율)
rows = []
for src in ["제목", "본문"]:
    a, b = f"{src}_7B", f"{src}_14B"
    for f in FIELDS:
        d = labels[[f"{a}_{f}", f"{b}_{f}"]].dropna()
        same = (d.iloc[:, 0] == d.iloc[:, 1]).sum()
        rows.append([src, f, len(d), same, round(same / len(d) * 100, 1)])
pd.DataFrame(rows, columns=["입력", "항목", "기사수", "일치", "일치율(%)"]).to_csv(
    OUT / "agreement_7b_14b.csv", index=False, encoding="utf-8-sig")
print(f"기사 {len(labels)}건 -> data/public/ 저장 완료")
