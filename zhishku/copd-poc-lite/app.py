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
    return q + (" " + " ".join(extra) if extra else "")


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
                out.append(r.json()["output"]["embeddings"][0]["embedding"])
                last_err = None
                break
            last_err = f"{r.status_code} {r.text[:120]}"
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
    top_k: int = 8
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


def keyword_fallback_hits(chunks: List[Dict[str, Any]], question: str):
    # 用于“是否提及X/有没有”类题目的兜底
    trigger = any(k in question for k in ["是否", "有没有", "有无", "提及", "出现", "支持", "能不能"])
    terms = [t for t in re.split(r"\W+", question) if len(t) >= 2]
    if not trigger:
        return False, []
    hits = []
    for c in chunks:
        score = sum(1 for t in terms if t in c["text"])
        if score >= 2:
            hits.append({"source": c["source"], "page": c["page"], "quote": c["text"][:200], "kw_score": score})
    hits.sort(key=lambda x: x["kw_score"], reverse=True)
    return True, hits[:8]


def retrieve(question: str, top_k: int = 8):
    idx = load_index()
    if not idx["chunks"]:
        return None

    chunks = idx["chunks"]
    corpus_docs = sorted({c["source"] for c in chunks})

    q = expand_query(question)
    q_emb = dashscope_embed([q])[0]

    q_terms = [t for t in re.split(r"\W+", question) if len(t) >= 2]
    scored = []
    for c in chunks:
        s = cosine(q_emb, c["embedding"])
        hit = sum(1 for t in q_terms if t in c["text"])
        s2 = s + min(0.1, hit * 0.01)
        scored.append((s2, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    evidence = [{
        "score": round(s, 4),
        "source": c["source"],
        "page": c["page"],
        "quote": c["text"][:24],
        "quote_long": c["text"][:220],
    } for s, c in top]

    hit_docs = sorted({e["source"] for e in evidence})
    missed_docs = [d for d in corpus_docs if d not in hit_docs]
    doc_counts = {d: sum(1 for e in evidence if e["source"] == d) for d in corpus_docs}

    kw_used, kw_hits = keyword_fallback_hits(chunks, question)

    return {
        "top": top,
        "evidence": evidence,
        "corpus_docs": corpus_docs,
        "hit_docs": hit_docs,
        "missed_docs": missed_docs,
        "doc_counts": doc_counts,
        "keyword_fallback_used": kw_used,
        "keyword_hits": kw_hits,
    }


@app.post("/ask")
def ask(req: AskReq):
    r = retrieve(req.question, req.top_k)
    if r is None:
        return {"ok": False, "message": "index empty, run /ingest first"}

    top = r["top"]
    evidence = r["evidence"]

    if top[0][0] < 0.2:
        return {
            "ok": True,
            "mode": "kb_refusal",
            "schema_ok": True,
            "answer": "当前知识库中暂无相关依据。",
            "evidence": evidence,
            "retrieval_meta": {
                "topk_hits": [{"source": e["source"], "page": e["page"]} for e in evidence],
                "corpus_docs": r["corpus_docs"],
                "hit_docs": r["hit_docs"],
                "missed_docs": r["missed_docs"],
                "keyword_fallback_used": r["keyword_fallback_used"],
                "search_hit": bool(evidence),
            }
        }

    # strict: 检索+受控生成（仍然只基于证据）
    if req.strict_kb:
        ev_lines = []
        for i, e in enumerate(evidence[:8], start=1):
            ev_lines.append(f"E{i}: [{e['source']} p.{e['page']}] {e['quote_long']}")

        strict_prompt = (
            "你是知识库评测回答器。只能基于给定证据回答，禁止外部知识。"
            "必须输出以下固定字段且仅输出这些字段：\n"
            "【题号】\n【文档直接支持的结论】(1-2句可判真伪)\n"
            "【依据1】(文档名+页码+10-25字短摘录)\n"
            "【依据2】(可省略)\n"
            "【如有必要的最小推断】(无/一句克制推断)\n"
            "【风险提示】\n【自检】本题是否存在超出文档的内容：是/否\n"
            "若证据不足，必须输出：现有文档不能直接支持这一结论，不能确定。"
        )
        strict_user = f"问题：{req.question}\n\n证据：\n" + "\n".join(ev_lines)
        ans = sf_chat(strict_prompt, strict_user)
        schema_ok = all(tag in ans for tag in ["【题号】", "【文档直接支持的结论】", "【依据1】", "【风险提示】", "【自检】"])
        if not schema_ok:
            ans = "ERROR: schema_violation"

        return {
            "ok": True,
            "mode": "strict_kb_controlled",
            "schema_ok": schema_ok,
            "answer": ans,
            "evidence": evidence,
            "retrieval_meta": {
                "topk_hits": [{"source": e["source"], "page": e["page"]} for e in evidence],
                "corpus_docs": r["corpus_docs"],
                "hit_docs": r["hit_docs"],
                "missed_docs": r["missed_docs"],
                "doc_counts": r["doc_counts"],
                "doc_quota_met_min1": all(v >= 1 for v in r["doc_counts"].values()),
                "doc_quota_met_min2": all(v >= 2 for v in r["doc_counts"].values()) if len(r["doc_counts"]) > 0 else False,
                "keyword_fallback_used": r["keyword_fallback_used"],
                "search_hit": bool(evidence),
            }
        }

    # 非strict（保留）
    context_parts = [f"[{e['source']} p.{e['page']}] {e['quote']}" for e in evidence[:6]]
    system_prompt = (
        "你是知识库问答助手。必须严格按以下schema输出且只能输出这些字段："
        "【题号】\n【文档直接支持的结论】\n【依据1】\n【依据2】(可选)\n"
        "【如有必要的最小推断】\n【风险提示】\n【自检】。"
        "若证据不足必须输出：现有文档不能直接支持这一结论，不能确定。"
    )
    user_prompt = f"问题：{req.question}\n\n证据：\n" + "\n".join(context_parts)
    ans = sf_chat(system_prompt, user_prompt)

    schema_ok = all(tag in ans for tag in ["【文档直接支持的结论】", "【风险提示】", "【自检】"]) 
    if not schema_ok:
        ans = "ERROR: schema_violation"

    return {
        "ok": True,
        "mode": "kb_plus_llm",
        "schema_ok": schema_ok,
        "answer": ans,
        "evidence": evidence,
        "retrieval_meta": {
            "topk_hits": [{"source": e["source"], "page": e["page"]} for e in evidence],
            "corpus_docs": r["corpus_docs"],
            "hit_docs": r["hit_docs"],
            "missed_docs": r["missed_docs"],
            "keyword_fallback_used": r["keyword_fallback_used"],
            "search_hit": bool(evidence),
        }
    }
