import os, uuid, re
from datetime import datetime, timezone
from pathlib import Path
import fitz
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .config import settings
from .security import current_user
from .db import connect
from .rag import index_document, answer_question

app = FastAPI(title="Hyundai AI Automotive Assistant", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.CORS_ORIGINS.split(",")], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

class ChatRequest(BaseModel):
    message: str

@app.get("/health")
def health(): return {"status": "ok"}

@app.get("/api/documents")
def documents(user=Depends(current_user)):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,file_name,model,uploaded_at,status,page_count,chunk_count,error FROM brochures WHERE owner_id=%s ORDER BY uploaded_at DESC", (user["id"],))
            rows = cur.fetchall()
    return [{"id":str(r[0]),"file_name":r[1],"model":r[2],"uploaded_at":r[3].isoformat(),"status":r[4],"page_count":r[5],"chunk_count":r[6],"error":r[7]} for r in rows]

@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...), user=Depends(current_user)):
    if file.content_type != "application/pdf" and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF brochures are supported")
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024: raise HTTPException(413, f"Maximum file size is {settings.MAX_UPLOAD_MB} MB")
    doc_id = str(uuid.uuid4())
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename or "brochure.pdf")
    path = str(Path(settings.UPLOAD_DIR) / f"{doc_id}_{safe_name}")
    with open(path, "wb") as out: out.write(data)
    try:
        pdf = fitz.open(path)
        first_text = " ".join(p.get_text() for p in list(pdf)[:3])
        model_match = re.search(r"\b(Alcazar|Creta|i20|Aura|Venue|Verna|Exter|Tucson|Kona)\b", first_text, re.I)
        model = model_match.group(1).title() if model_match else None
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO brochures(id,owner_id,file_name,model,status,storage_path,file_data) VALUES (%s,%s,%s,%s,'processing',%s,%s)", (doc_id,user["id"],file.filename,model,path,data))
            conn.commit()
        index_document(doc_id, user["id"], path)
        return {"id":doc_id,"status":"ready","model":model}
    except Exception as exc:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE brochures SET status='failed',error=%s WHERE id=%s", (str(exc)[:500],doc_id))
            conn.commit()
        raise HTTPException(500, f"Brochure processing failed: {str(exc)}")

@app.get("/api/documents/{document_id}/file")
def view_document(document_id: str, user=Depends(current_user)):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT file_name,storage_path,file_data FROM brochures WHERE id=%s AND owner_id=%s", (document_id,user["id"]))
            row=cur.fetchone()
    if not row: raise HTTPException(404,"Document file not found")
    if row[2] is not None:
        name = re.sub(r"[^A-Za-z0-9._-]", "_", row[0] or "brochure.pdf")
        return Response(content=bytes(row[2]), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})
    if not os.path.exists(row[1]): raise HTTPException(404,"Document file not found")
    return FileResponse(row[1], media_type="application/pdf", filename=row[0], content_disposition_type="inline")

@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str, user=Depends(current_user)):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT storage_path FROM brochures WHERE id=%s AND owner_id=%s", (document_id,user["id"]))
            row=cur.fetchone()
            if not row: raise HTTPException(404,"Document not found")
            cur.execute("DELETE FROM brochures WHERE id=%s AND owner_id=%s", (document_id,user["id"]))
        conn.commit()
    try: os.remove(row[0])
    except OSError: pass
    return {"deleted":True}

@app.post("/api/chat")
def chat(body: ChatRequest, user=Depends(current_user)):
    if not body.message.strip(): raise HTTPException(400,"Message cannot be empty")
    try: return answer_question(body.message.strip(), user["id"])
    except Exception as exc: raise HTTPException(500, str(exc))
