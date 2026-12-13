from fastapi import APIRouter, HTTPException, UploadFile
from sqlmodel import select

from app.deps import SessionDep, UploadsDirDep
from app.models import Statement
from app.services import ingest

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

router = APIRouter(prefix="/api/statements", tags=["statements"])


def _get_statement(session: SessionDep, statement_id: int) -> Statement:
    statement = session.get(Statement, statement_id)
    if statement is None:
        raise HTTPException(404, "Statement not found.")
    return statement


@router.get("")
def list_statements(session: SessionDep) -> list[Statement]:
    return list(session.exec(select(Statement).order_by(Statement.id.desc())))


@router.post("", status_code=201)
def upload_statement(file: UploadFile, session: SessionDep, uploads_dir: UploadsDirDep) -> Statement:
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Only PDF statements are supported.")
    try:
        return ingest.ingest(session, uploads_dir, file.filename or "statement.pdf", content)
    except ingest.DuplicateStatement as error:
        raise HTTPException(409, str(error)) from error


@router.post("/{statement_id}/parse")
def retry_statement(statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep) -> Statement:
    statement = _get_statement(session, statement_id)
    return ingest.parse_statement(session, uploads_dir, statement)


@router.delete("/{statement_id}", status_code=204)
def delete_statement(statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep) -> None:
    ingest.delete_statement(session, uploads_dir, _get_statement(session, statement_id))
