import re
import fitz
from openai import OpenAI
from .config import settings
from .db import connect

client = OpenAI(
    api_key=settings.OPENAI_API_KEY or "local",
    base_url=settings.OPENAI_BASE_URL or None,
)

def extract_pages(path: str):
    doc = fitz.open(path)
    return [(i + 1, page.get_text("text").strip()) for i, page in enumerate(doc) if page.get_text("text").strip()]

def chunk_text(text: str, size=1100, overlap=180):
    words = text.split()
    chunks, start = [], 0
    while start < len(words):
        part = " ".join(words[start:start + size])
        if part.strip(): chunks.append(part)
        start += max(1, size - overlap)
    return chunks

def embed(texts: list[str]):
    result = client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=texts)
    dim = settings.EMBEDDING_DIM
    vectors = []
    for item in result.data:
        vector = list(item.embedding)
        # Local models may emit fewer dimensions than the pgvector column.
        # Zero-padding preserves cosine similarity against a shorter vector.
        if len(vector) < dim:
            vector += [0.0] * (dim - len(vector))
        vectors.append(vector[:dim])
    return vectors

def index_document(document_id: str, owner_id: str, path: str):
    pages = extract_pages(path)
    rows = []
    for page_no, page_text in pages:
        for chunk in chunk_text(page_text):
            rows.append((page_no, chunk))
    if not rows:
        raise ValueError("No extractable text found. This PDF may be scanned; OCR is not enabled yet.")
    vectors = embed([r[1] for r in rows])
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM brochure_chunks WHERE document_id = %s", (document_id,))
            for (page_no, content), vector in zip(rows, vectors):
                cur.execute("INSERT INTO brochure_chunks(document_id, owner_id, page_number, content, embedding) VALUES (%s,%s,%s,%s,%s)",
                            (document_id, owner_id, page_no, content, vector))
            cur.execute("UPDATE brochures SET status='ready', page_count=%s, chunk_count=%s, error=NULL WHERE id=%s", (len(pages), len(rows), document_id))
        conn.commit()

def retrieve(question: str, owner_id: str, limit=12):
    vector = embed([question])[0]
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT c.content, c.page_number, b.model, b.file_name, b.id
                FROM brochure_chunks c JOIN brochures b ON b.id=c.document_id
                WHERE c.owner_id=%s AND b.status='ready'
                ORDER BY c.embedding <=> %s::vector LIMIT %s""", (owner_id, vector, limit))
            return cur.fetchall()

def answer_question(question: str, owner_id: str):
    hits = retrieve(question, owner_id)
    if not hits:
        return {"answer": "I don't have any processed Hyundai brochures to consult yet. Upload the relevant brochure and try again.", "sources": []}
    context, sources = [], []
    for i, (content, page, model, filename, doc_id) in enumerate(hits, 1):
        context.append(f"[Source {i} | {filename} | {model or 'Model not identified'} | page {page}]\n{content}")
        sources.append({"document_id": str(doc_id), "file_name": filename, "model": model, "page": page, "excerpt": content[:260]})
    system = """You are Hyundai Automotive Assistant, a careful automotive consultant. Answer ONLY from the supplied brochure excerpts. Never infer or invent specifications, prices, availability, variant features, or safety ratings. If the excerpts do not establish a fact, clearly say the uploaded brochures do not provide that information. Compare only supported attributes. Use concise headings and markdown tables when comparing vehicles or variants. In comparison tables, write "Not stated in brochure excerpts" instead of leaving a cell blank, and never merge distinct engine or transmission combinations. Give practical recommendations based on the customer's stated needs, explain trade-offs, and cite claims inline as [Source N, page X]. Distinguish model year and variant when the source does. Do not treat outside knowledge as brochure evidence."""
    response = client.chat.completions.create(model=settings.OPENAI_CHAT_MODEL, temperature=0.15,
        messages=[{"role":"system","content":system}, {"role":"user","content":f"BROCHURE EXCERPTS:\n\n{chr(10).join(context)}\n\nCUSTOMER QUESTION: {question}"}])
    return {"answer": response.choices[0].message.content, "sources": sources}
