"""Retrieval + grounded generation with Gemini."""
import json
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from ingest import get_collection

load_dotenv()
TOP_K = 5
NOT_FOUND = "[not found]"

PROMPT = """You are a strict question-answering assistant.
Answer the question using ONLY the context chunks below. Do NOT use any outside knowledge.
If the answer is not clearly and explicitly present in the context, the answer must be exactly: [not found]

Return ONLY JSON in this form:
{{"answer": "<answer or [not found]>", "used_chunk_ids": ["<chunk_id>", ...]}}
"used_chunk_ids" must list only the chunk ids that actually contain the answer (empty list if [not found]).

CONTEXT:
{context}

QUESTION: {question}
"""

_client = None


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set in .env")
        _client = genai.Client(api_key=key)
    return _client


def retrieve(question: str, k: int = TOP_K):
    res = get_collection().query(query_texts=[question], n_results=k)
    return [
        {"id": cid, "text": doc, "page": meta["page"]}
        for cid, doc, meta in zip(res["ids"][0], res["documents"][0], res["metadatas"][0])
    ]


def _parse_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def _generate(prompt: str, retries: int = 6):
    """Call Gemini, retrying transient 429/5xx errors with exponential backoff."""
    for attempt in range(retries):
        try:
            return _get_client().models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
            )
        except (errors.ServerError, errors.ClientError) as e:
            if getattr(e, "code", None) not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise
            wait = 2 ** attempt * 3
            print(f"  Gemini busy ({e.code}), retrying in {wait}s...")
            time.sleep(wait)


def answer(question: str) -> dict:
    chunks = retrieve(question)
    context = "\n\n".join(f"[Page {c['page']} | {c['id']}]\n{c['text']}" for c in chunks)
    resp = _generate(PROMPT.format(context=context, question=question))
    try:
        data = _parse_json(resp.text)
    except (json.JSONDecodeError, TypeError):
        return {"answer": NOT_FOUND, "sources": []}

    ans = str(data.get("answer", "")).strip()
    if not ans or "not found" in ans.lower():
        return {"answer": NOT_FOUND, "sources": []}

    by_id = {c["id"]: c for c in chunks}
    used = [cid for cid in data.get("used_chunk_ids", []) if cid in by_id]
    sources = [f"Page {by_id[cid]['page']} ({cid})" for cid in dict.fromkeys(used)]
    return {"answer": ans, "sources": sources}
