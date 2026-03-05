import os, json, re
from pathlib import Path
from typing import List, Dict, Any

import requests
from fastapi import FastAPI
from pydantic import BaseModel
from pypdf import PdfReader

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
INDEX_FILE = DATA / "index.json"
PDF_DIR = Path(r"X:\zhishku")

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
SF_LLM_API_KEY = os.getenv("SF_LLM_API_KEY", "")

app = FastAPI(title="COPD-KB-Lite")

# 简单术语扩展（提高召回稳定性）
QUERY_EXPAND = {
    "人工智能": ["AI", "智能", "机器学习", "深度学习"],
    "图灵测试": ["Turing Test", "模仿游戏"],
    "泛化误差": ["generalization error"],
    "经验误差": ["empirical error"],
}


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 100) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i + chunk_size])
        i += max(1, chunk_size - overlap)
    return chunks


def expand_query(q: str) -> str:
    extra = []
    for k, vs in QUERY_EXPAND.items():
        if k in q:
            extra.extend(vs)
    if not extra:
        return q
    return q + " " + " ".join(extra)


def dashscope_embed(texts: List[str]) -> List[List[float]]:
    url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"
    headers = {
        "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        "Content-Type": "application/json",
    }
    out = []
    for t in texts:
        last_err = None
        for model in ["tongyi-embedding-vision-flash", "text-embedding-v3"]:
            payload = {"model": model, "input": {"texts": [t]}}
            r = requests.post(url, headers=headers, json=payload, timeout=60)
            if r.status_code < 400:
                data = r.json()
                out.append(data["output"]["embeddings"][0]["embedding"])
                last_err = None
                break
            last_err = f"{r.status_code} {r.text[:200]}"
        if last_err is not None:
            raise RuntimeError(f"DashScope embedding failed: {last_err}")
    return out


def cosine(a, b):
    dot, na, nb = 0.0, 0.0, 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    den = (na ** 0.5) * (nb ** 0.5)
    return (dot / den) if den else 0.0


def sf_chat(system_prompt: str, user_prompt: str) -> str:
    url = "https://api.siliconflow.cn/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {SF_LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "deepseek-ai/DeepSeek-V3.2",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.1,
    }
    r = requests.post(url, headers=headers, json=payload, timeout=120)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def load_index() -> Dict[str, Any]:
    if INDEX_FILE.exists():
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    return {"chunks": []}


def save_index(index: Dict[str, Any]):
    INDEX_FILE.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")


class AskReq(BaseModel):
    question: str
    top_k: int = 5
    # strict_kb=True: 不走大模型，仅知识库抽取式输出
    strict_kb: bool = True


@app.get("/health")
def health():
    return {
        "ok": True,
        "has_dashscope_key": bool(DASHSCOPE_API_KEY),
        "has_sf_key": bool(SF_LLM_API_KEY),
        "index_exists": INDEX_FILE.exists(),
    }


@app.post("/ingest")
def ingest():
    pdfs = [p for p in PDF_DIR.glob("*.pdf")]
    chunks_meta = []
    for p in pdfs:
        reader = PdfReader(str(p))
        for page_no, page in enumerate(reader.pages, start=1):
            txt = page.extract_text() or ""
            for c in chunk_text(txt):
                chunks_meta.append({"source": p.name, "page": page_no, "text": c})

    texts = [x["text"] for x in chunks_meta]
    embs = dashscope_embed(texts)
    for i, e in enumerate(embs):
        chunks_meta[i]["embedding"] = e

    save_index({"chunks": chunks_meta})
    return {"ok": True, "pdf_count": len(pdfs), "chunk_count": len(chunks_meta)}


def retrieve(question: str, top_k: int = 5):
    idx = load_index()
    if not idx["chunks"]:
        return [], []

    q = expand_query(question)
    q_emb = dashscope_embed([q])[0]

    scored = []
    q_terms = [t for t in re.split(r"\W+", question) if len(t) >= 2]
    for c in idx["chunks"]:
        s = cosine(q_emb, c["embedding"])
        # 关键词命中加权（提升定义类问题召回）
        hit = sum(1 for t in q_terms if t in c["text"])
        s2 = s + min(0.08, hit * 0.01)
        scored.append((s2, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    evidence = []
    for s, c in top:
        evidence.append({
            "score": round(s, 4),
            "source": c["source"],
            "page": c["page"],
            "quote": c["text"][:260],
        })
    return top, evidence


@app.post("/ask")
def ask(req: AskReq):
    top, evidence = retrieve(req.question, req.top_k)
    if not top:
        return {"ok": False, "message": "index empty, run /ingest first"}

    if top[0][0] < 0.2:
        return {
            "ok": True,
            "mode": "kb_refusal",
            "answer": "当前知识库中暂无相关依据。",
            "evidence": evidence,
        }

    # 100%知识库输出模式：不调用大模型，抽取式结果
    if req.strict_kb:
        lines = [
            "【结论】",
            "基于当前知识库检索到的证据，相关依据如下。",
            "【依据】",
        ]
        for i, e in enumerate(evidence[:5], start=1):
            lines.append(f"{i}. [{e['source']} p.{e['page']}] {e['quote']}")
        lines.append("【来源】见上述证据条目。")
        return {
            "ok": True,
            "mode": "strict_kb_extractive",
            "answer": "\n".join(lines),
            "evidence": evidence,
        }

    # 非strict模式：允许大模型在证据内组织表达
    context_parts = [f"[{c['source']} p.{c['page']}] {c['text']}" for _, c in top[:5]]
    system_prompt = "你是知识库问答助手。只能基于给定证据回答。输出：结论、依据、来源。若证据不足必须回答：当前知识库中暂无相关依据。"
    user_prompt = f"问题：{req.question}\n\n证据：\n" + "\n\n".join(context_parts)
    ans = sf_chat(system_prompt, user_prompt)
    return {"ok": True, "mode": "kb_plus_llm", "answer": ans, "evidence": evidence}
