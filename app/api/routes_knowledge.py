from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.schemas import KnowledgeDocumentRead
from app.application.retrieval_service import RetrievalService
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(prefix="/api/knowledge/documents", tags=["knowledge"])


@router.post("", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...), db: Session = Depends(get_db)
) -> KnowledgeDocumentRead:
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Document exceeds upload size limit")
    try:
        document = RetrievalService(db, settings).index_bytes(
            file.filename or "document.txt", content
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result = KnowledgeDocumentRead.model_validate(document)
    result.chunk_count = len(document.chunks)
    return result


@router.get("", response_model=list[KnowledgeDocumentRead])
def list_documents(db: Session = Depends(get_db)) -> list[KnowledgeDocumentRead]:
    documents = RetrievalService(db, get_settings()).list_documents()
    return [
        KnowledgeDocumentRead.model_validate(document).model_copy(
            update={"chunk_count": len(document.chunks)}
        )
        for document in documents
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> Response:
    if not RetrievalService(db, get_settings()).delete_document(document_id):
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
