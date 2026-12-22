# 4단계: A100 + Qwen2.5-14B로 기사 "본문"에서 정보 추출
# 실행: python extract_body_14b.py   ->  result_body_14b.csv 생성 (중간중간 자동 저장)
# (제목만 분석한 result_14b.csv와 같은 항목이라 서로 비교할 수 있습니다)
import json
import re

import pandas as pd
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-14B-Instruct"
BATCH = 16          # 본문은 길어서 제목보다 작게 (메모리 부족 오류가 나면 8로)
MAX_CHARS = 1500    # 본문 앞부분만 사용 (기사 핵심은 대부분 앞에 있음)

PROMPT = """다음은 실종 관련 뉴스 기사이다. 아래 형식의 JSON 하나로만 답하라. 알 수 없는 항목은 null.
{"관련여부": 실제 사람의 실종 사건이면 true 아니면 false,
 "지역": 시·도 이름 (예: "경기", "서울", "부산"),
 "연령대": "아동", "10대", "20~50대", "60대 이상" 중 하나,
 "실종자유형": "아동", "치매노인", "장애인", "일반성인", "기타" 중 하나,
 "결과": "수색중", "생존발견", "사망발견", "불명" 중 하나,
 "요약": 사건 내용을 한 문장으로}
"""

print("모델 불러오는 중...")
tok = AutoTokenizer.from_pretrained(MODEL, padding_side="left")
model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16, device_map="cuda")

df = pd.read_csv("news_body.csv")
df = df[df["status"] == "성공"].reset_index(drop=True)
print(f"본문이 있는 기사 {len(df)}건 처리 시작")


def make_prompt(title, body):
    text = f"{PROMPT}\n제목: {title}\n본문: {str(body)[:MAX_CHARS]}"
    msgs = [{"role": "user", "content": text}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


results = []
for i in range(0, len(df), BATCH):
    part = df.iloc[i:i + BATCH]
    prompts = [make_prompt(t, b) for t, b in zip(part["title"], part["body"])]
    enc = tok(prompts, return_tensors="pt", padding=True).to("cuda")
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=250, do_sample=False)
    for (_, row), o in zip(part.iterrows(), out):
        text = tok.decode(o[enc.input_ids.shape[1]:], skip_special_tokens=True)
        m = re.search(r"\{.*\}", text, re.S)
        try:
            info = json.loads(m.group()) if m else {}
        except json.JSONDecodeError:
            info = {}
        r = row.drop(labels=["body"]).to_dict()  # 결과 파일이 너무 커지지 않게 본문은 제외
        results.append({**r, **info, "llm_raw": text})
    print(f"{min(i + BATCH, len(df))}/{len(df)} 완료")
    pd.DataFrame(results).to_csv("result_body_14b.csv", index=False, encoding="utf-8-sig")

print("\nresult_body_14b.csv 저장 완료")
