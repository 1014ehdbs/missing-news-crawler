# missing-news-crawler

실종 관련 뉴스 수집·분석 크롤러

구글 뉴스에서 실종 관련 기사를 모으고, 대형언어모델(LLM)로 지역·연령대·실종자 유형·결과를 분류합니다.

## 전체 흐름

| 단계 | 파일 | 하는 일 | 결과 파일 |
|---|---|---|---|
| 1 | `src/crawl/collect.py` | 구글 뉴스 RSS에서 검색어 6개로 기사 목록 수집 (2025-01 ~ 2026-11, 월 단위 검색) | `news.csv` |
| 2 | `src/classify/extract.py` | Qwen2.5-**7B**로 **제목** 분류 | `result.csv` |
| 2 | `src/classify/extract_14b.py` | Qwen2.5-**14B**로 **제목** 분류 | `result_14b.csv` |
| 3 | `src/crawl/fetch_body.py` | 기사 본문 수집 | `news_body.csv` |
| 3 | `src/crawl/retry_body.py` | 실패한 본문만 천천히 다시 수집 | `news_body.csv` |
| 4 | `src/classify/extract_body.py` | Qwen2.5-**7B**로 **본문** 분류 | `result_body.csv` |
| 4 | `src/classify/extract_body_14b.py` | Qwen2.5-**14B**로 **본문** 분류 | `result_body_14b.csv` |
| 5 | `src/make_public_data.py` | 원문을 빼고 공개용 데이터 생성 | `data/public/*.csv` |

## 실행 방법

1~4단계 코드는 실행한 폴더에서 CSV를 읽고 저장하므로 `data/raw` 안에서 실행합니다. 2·4단계는 NVIDIA GPU가 필요합니다(A100에서 실행).

```bash
pip install -r requirements.txt

cd data/raw
python ../../src/crawl/collect.py
python ../../src/classify/extract.py
python ../../src/crawl/fetch_body.py
python ../../src/classify/extract_body.py
# 14B 모델은 extract_14b.py, extract_body_14b.py

cd ../..
python src/make_public_data.py   # 결과 파일 4개가 모두 있어야 함
```

`requirements.txt`의 버전은 실험 당시 버전을 기록한 것이 아닙니다.

## 데이터

기사 제목·본문·요약·링크·언론사는 저작권과 개인정보 때문에 올리지 않습니다. `data/public/`에는 분류 값만 있습니다.

- `labels.csv`: 기사 3,896건의 보도월, 검색어, 분류 결과. `id`는 원본 `news.csv`의 행 순서입니다.
- `summary.csv`: `관련여부`가 "예"인 기사의 항목별 건수와 비율
- `agreement_7b_14b.csv`: 7B와 14B의 답이 같은 비율

| 값 | 뜻 |
|---|---|
| 빈칸 | 본문을 수집하지 못해 분류하지 않음 |
| 미상 | 모델이 null로 답했거나 답이 없음 |
| 해석불가 | 답은 했지만 정해진 항목으로 볼 수 없음 (예: `生前发现`) |
| 복수 | 두 개 이상을 답함 |

7B 모델은 `결과`를 한자가 섞인 말로 답한 경우가 있어, 뜻이 분명한 값만 통일했습니다. 규칙은 `src/make_public_data.py`에 있습니다.

## 한계

- 건수는 **사건 수가 아니라 기사 수**입니다. 한 사건을 여러 기사가 다루면 여러 번 셉니다.
- 분류 값은 LLM의 답입니다. 사람이 확인한 정답과 비교한 정확도는 이 저장소에 없습니다. 일치율은 정확도가 아닙니다.
- 본문 분류는 검색어 "실종"의 기사 1,289건만 시도해 1,173건을 얻은 결과입니다. 제목 분류와 대상이 달라 건수를 바로 비교할 수 없습니다.
- 한 번 검색에 나오는 기사 수가 약 100건으로 제한되어 전체 기사를 모은 것이 아닙니다.

## AI 사용

- `src/`의 코드는 Anthropic의 Claude가 작성했습니다.
- 기사 분류에는 Qwen2.5-7B-Instruct와 Qwen2.5-14B-Instruct를 사용했습니다.
