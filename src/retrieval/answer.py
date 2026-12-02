import json
import re

import httpx

OLLAMA_URL = "http://127.0.0.1:11434"
MODEL = "qwen2.5:7b-instruct"
MIN_QUOTE_CHARS = 3

SYSTEM_PROMPT = (
    "You answer questions about insurance documents using ONLY the numbered "
    "context passages. Reply with JSON only, in exactly this shape: "
    '{"can_answer": true or false, "answer": "<short answer>", '
    '"citations": [{"chunk_id": "<id copied from the context>", '
    '"quote": "<text copied exactly from that passage that supports the answer>"}]}. '
    "Rules: copy each quote exactly, character for character, from the passage; "
    "use at most 2 citations; if the passages do not state the specific "
    'information asked for (for example the requested field is missing), set '
    'can_answer to false, answer to "" and citations to []; never use outside '
    "knowledge; never guess. Write the answer using numbers and names exactly "
    "as they appear in your quote, and copy the full chunk_id exactly as shown, "
    "including the :p1:c1 style suffix."
)


def build_messages(question, hits):
    parts = [f"[{i}] chunk_id: {h['chunk_id']}\n{h['text']}" for i, h in enumerate(hits, 1)]
    user = f"Question: {question}\n\nContext passages:\n\n" + "\n\n".join(parts)
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def call_ollama(messages, model=MODEL, url=OLLAMA_URL, timeout=180):
    resp = httpx.post(
        f"{url}/api/chat",
        json={
            "model": model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 400},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def find_quote(quote, text):

    words = str(quote).split()
    if not words or len(" ".join(words)) < MIN_QUOTE_CHARS:
        return None
    pattern = r"\s+".join(re.escape(w) for w in words)
    match = re.search(pattern, text)
    return (match.start(), match.end()) if match else None


NUM_RE = re.compile(r"\d[\d,./-]*\d|\d")


def resolve_chunk(chunk_id, by_id):
   
    if chunk_id in by_id:
        return by_id[chunk_id]
    if isinstance(chunk_id, str) and chunk_id:
        matches = [h for k, h in by_id.items() if k.startswith(chunk_id + ":")]
        if len(matches) == 1:
            return matches[0]
    return None


def numbers_supported(answer, citations):
   
    text = " ".join(c["quote"] for c in citations)
    return all(token in text for token in NUM_RE.findall(answer))


def validate_citations(citations, hits):
    by_id = {h["chunk_id"]: h for h in hits}
    valid = []
    if not isinstance(citations, list):
        return valid
    for c in citations:
        if not isinstance(c, dict):
            continue
        hit = resolve_chunk(c.get("chunk_id"), by_id)
        if hit is None:
            continue
        span = find_quote(c.get("quote", ""), hit["text"])
        if span is None:
            continue
        valid.append({
            "chunk_id": hit["chunk_id"],
            "quote": hit["text"][span[0]:span[1]],
            "start": span[0],
            "end": span[1],
        })
    return valid


def _decline(reason, ids, raw=None):
    return {"answer": None, "declined": True, "reason": reason, "citations": [],
            "context_chunk_ids": ids, "raw_model_output": raw}


def answer_question(question, hits, llm=call_ollama, min_score=None, max_chunks=5):
    hits = list(hits)[:max_chunks]
    ids = [h["chunk_id"] for h in hits]
    if not hits:
        return _decline("no_evidence", ids)
    if min_score is not None and hits[0]["score"] < min_score:
        return _decline("weak_retrieval", ids)
    try:
        raw = llm(build_messages(question, hits))
    except Exception as exc:
        return _decline("llm_error", ids, str(exc))
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return _decline("bad_model_output", ids, raw)
    if not isinstance(data, dict):
        return _decline("bad_model_output", ids, raw)
    if not data.get("can_answer"):
        return _decline("model_declined", ids, raw)
    answer = str(data.get("answer") or "").strip()
    if not answer:
        return _decline("empty_answer", ids, raw)
    valid = validate_citations(data.get("citations"), hits)
    if not valid:
        return _decline("no_valid_citation", ids, raw)
    if not numbers_supported(answer, valid):
        return _decline("answer_not_supported", ids, raw)
    return {"answer": answer, "declined": False, "reason": None, "citations": valid,
            "context_chunk_ids": ids, "raw_model_output": raw}
