"""Semantic ETL document ingestion and grounded Document RAG status routes."""

import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from core.modes.security import verify_moka_token

router = APIRouter(prefix="/api/documents", dependencies=[Depends(verify_moka_token)])

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}
MAX_DOCUMENT_UPLOAD_MB = int(os.getenv("MAX_DOCUMENT_UPLOAD_MB", "50"))


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Reads an UploadFile in chunks while enforcing a hard size limit."""
    chunks = []
    total = 0
    chunk_size = 1024 * 1024  # 1 MiB
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {MAX_DOCUMENT_UPLOAD_MB} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/upload")
async def upload_document_endpoint(
    file: UploadFile = File(...),
    namespace: str = Form("documents"),
):
    """
    Directly submits an uploaded PDF/DOCX/TXT/MD file to the Semantic ETL Pipeline
    background ingestion worker. Returns HTTP 202 tracking info with job_id.
    """
    from actions.digital.semantic_etl_client import SemanticETLError, async_upload_document_bytes

    safe_filename = os.path.basename((file.filename or "").strip())
    if not safe_filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid filename.")

    ext = os.path.splitext(safe_filename)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))}.",
        )

    max_bytes = MAX_DOCUMENT_UPLOAD_MB * 1024 * 1024
    content = await _read_bounded_upload(file, max_bytes)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    clean_namespace = (namespace or "documents").strip() or "documents"
    try:
        res = await async_upload_document_bytes(
            content,
            safe_filename,
            namespace=clean_namespace,
            content_type=file.content_type,
        )
        if isinstance(res, dict) and res.get("status") == "error":
            raise HTTPException(status_code=502, detail=res.get("message") or "Document upload failed.")
        resp_status = (
            status.HTTP_202_ACCEPTED
            if isinstance(res, dict) and res.get("job_id")
            else status.HTTP_200_OK
        )
        return JSONResponse(status_code=resp_status, content=res)
    except HTTPException:
        raise
    except SemanticETLError as e:
        print(f"[Web API Error] Document upload relay failed ({e.status_code}): {e.detail}")
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        print(f"[Web API Error] Document upload relay failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/jobs/{job_id}")
async def get_document_job_status_endpoint(job_id: str):
    """
    Queries real-time ingestion status and progress for a document job.
    """
    from actions.digital.semantic_etl_client import SemanticETLError, async_get_job_status

    try:
        res = await async_get_job_status(job_id)
        if isinstance(res, dict) and res.get("status") == "error":
            raise HTTPException(status_code=502, detail=res.get("message") or "Job status query failed.")
        return res
    except HTTPException:
        raise
    except SemanticETLError as e:
        print(f"[Web API Error] Job status query failed ({e.status_code}): {e.detail}")
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        print(f"[Web API Error] Job status query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def get_document_rag_health_endpoint():
    """
    Checks operational health and connection state of the Semantic ETL microservice.
    """
    from actions.digital.semantic_etl_client import async_get_health_status

    return await async_get_health_status()
