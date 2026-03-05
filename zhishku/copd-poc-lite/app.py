import os, json, math, re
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


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 100) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks = []
    i = 0
    while i < len(text):
        chunks.append(text[i:i+chunk_size])
        i += max(1, chunk_size - overlap)
    return chunks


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
            payload = {
                "model": model,
                "input": {"texts": [t]}
            }
            r = requests.post(url, headers=headers, json=payload, timeout=60)
            if r.status_code < 400:
                data = r.json()
                emb = data["output"]["embeddings"][0]["embedding"]
                out.append(emb)
                last_err = None
                break
            else:
                last_err = f"{r.status_code} {r.text[:200]}"
        if last_err is not None:
            raise RuntimeError(f"DashScope embedding failed: {last_err}")
    return out


def cosine(a, b):
    dot = 0.0
    na = 0.0
    nb = 0.0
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
        "temperature": 0.1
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
        for i, page in enumerate(reader.pages, start=1):
            txt = page.extract_text() or ""
            for c in chunk_text(txt):
                chunks_meta.append({
                    "source": p.name,
                    "page": i,
                    "text": c
                })
    texts = [x["text"] for x in chunks_meta]
    embs = dashscope_embed(texts)
    for i, e in enumerate(embs):
        chunks_meta[i]["embedding"] = e
    index = {"chunks": chunks_meta}
    save_index(index)
    return {"ok": True, "pdf_count": len(pdfs), "chunk_count": len(chunks_meta)}


@app.post("/ask")
def ask(req: AskReq):
    idx = load_index()
    if not idx["chunks"]:
        return {"ok": False, "message": "index empty, run /ingest first"}

    q_emb = dashscope_embed([req.question])[0]
    scored = []
    for c in idx["chunks"]:
        s = cosine(q_emb, c["embedding"])
        scored.append((s, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:req.top_k]

    evidence = []
    context_parts = []
    for s, c in top:
        evidence.append({
            "score": round(s, 4),
            "source": c["source"],
            "page": c["page"],
            "quote": c["text"][:220]
        })
        context_parts.append(f"[{c['source']} p.{c['page']}] {c['text']}")

    if top[0][0] < 0.2:
        return {
            "ok": True,
            "answer": "当前知识库中暂无相关依据。",
            "evidence": evidence,
        }

    system_prompt = "你是知识库问答助手。只能基于给定证据回答。输出：结论、依据、来源。若证据不足必须回答：当前知识库中暂无相关依据。"
    user_prompt = f"问题：{req.question}\n\n证据：\n" + "\n\n".join(context_parts)
    ans = sf_chat(system_prompt, user_prompt)

    return {"ok": True, "answer": ans, "evidence": evidence}
