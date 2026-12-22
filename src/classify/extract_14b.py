# 2단계: A100 + Qwen2.5-14B로 기사 제목에서 정보 추출
# 실행: python extract_14b.py   ->  result_14b.csv 생성 (중간중간 자동 저장)
import json
import re

import pandas as pd
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-14B-Instruct"
BATCH = 32  # 한 번에 처리할 기사 수 (GPU 메모리 부족 오류가 나면 16으로 줄이기)

PROMPT = """다음은 실종 관련 뉴스 기사 제목이다. 아래 형식의 JSON 하나로만 답하라. 알 수 없는 항목은 null.
{"관련여부": 실제 사람의 실종 사건이면 true 아니면 false,
 "지역": 시·도 이름 (예: "경기", "서울", "부산"),
 "연령대": "아동", "10대", "20~50대", "60대 이상" 중 하나,
 "실종자유형": "아동", "치매노인", "장애인", "일반성인", "기타" 중 하나,
 "결과": "수색중", "생존발견", "사망발견", "불명" 중 하나}
제목: """

print("모델 불러오는 중... (처음엔 다운로드로 몇 분 걸림)")
tok = AutoTokenizer.from_pretrained(MODEL, padding_side="left")
model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=torch.bfloat16, device_map="cuda")

df = pd.read_csv("news.csv")
print(f"기사 {len(df)}건 처리 시작")


def make_prompt(title):
    msgs = [{"role": "user", "content": PROMPT + title}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


results = []
for i in range(0, len(df), BATCH):
    part = df.iloc[i:i + BATCH]
    enc = tok([make_prompt(t) for t in part["title"]], return_tensors="pt", padding=True).to("cuda")
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=150, do_sample=False)
    for (_, row), o in zip(part.iterrows(), out):
        text = tok.decode(o[enc.input_ids.shape[1]:], skip_special_tokens=True)
        m = re.search(r"\{.*\}", text, re.S)
        try:
            info = json.loads(m.group()) if m else {}
        except json.JSONDecodeError:
            info = {}
        results.append({**row.to_dict(), **info, "llm_raw": text})
    print(f"{min(i + BATCH, len(df))}/{len(df)} 완료")
    pd.DataFrame(results).to_csv("result_14b.csv", index=False, encoding="utf-8-sig")

print("\nresult_14b.csv 저장 완료")
