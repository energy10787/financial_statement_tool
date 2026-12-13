from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from sqlmodel import select

from app.deps import SessionDep, UploadsDirDep
from app.models import Statement, StatementRead
from app.services import ingest
from app.services.diagnosis import Diagnosis, diagnose

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

router = APIRouter(prefix="/api/statements", tags=["statements"])


def _get_statement(session: SessionDep, statement_id: int) -> Statement:
    statement = session.get(Statement, statement_id)
    if statement is None:
        raise HTTPException(404, "Statement not found.")
    return statement


def _to_read(session: SessionDep, statement: Statement) -> StatementRead:
    account_ids = {statement.account_id} - {None}
    for table in ingest.RESULT_TABLES:
        account_ids |= set(
            session.exec(select(table.account_id).where(table.statement_id == statement.id))
        )
    return StatementRead(
        **statement.model_dump(exclude={"sha256", "account_id"}), account_ids=sorted(account_ids)
    )


@router.get("")
def list_statements(session: SessionDep) -> list[StatementRead]:
    statements = session.exec(select(Statement).order_by(Statement.id.desc()))
    return [_to_read(session, statement) for statement in statements]


@router.post("", status_code=201)
def upload_statement(file: UploadFile, session: SessionDep, uploads_dir: UploadsDirDep) -> StatementRead:
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Only PDF statements are supported.")
    try:
        statement = ingest.ingest(
            session, uploads_dir, file.filename or "statement.pdf", content
        )
    except ingest.DuplicateStatement as error:
        raise HTTPException(409, str(error)) from error
    return _to_read(session, statement)


@router.post("/{statement_id}/parse")
def retry_statement(statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep) -> StatementRead:
    statement = _get_statement(session, statement_id)
    return _to_read(session, ingest.parse_statement(session, uploads_dir, statement))


@router.get("/{statement_id}/diagnosis")
def diagnose_statement(
    statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep
) -> Diagnosis:
    statement = _get_statement(session, statement_id)
    return diagnose(ingest.pdf_path(uploads_dir, statement).read_bytes())


@router.get("/{statement_id}/report")
def download_report(
    statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep
) -> PlainTextResponse:
    """The masked report as a file. Its name does not mention the statement."""
    report = diagnose_statement(statement_id, session, uploads_dir).report
    if report is None:
        raise HTTPException(404, "This PDF has no text to report on.")
    return PlainTextResponse(
        report, headers={"Content-Disposition": 'attachment; filename="statement-layout.txt"'}
    )


@router.delete("", status_code=204)
def delete_all_statements(session: SessionDep, uploads_dir: UploadsDirDep) -> None:
    ingest.delete_all_statements(session, uploads_dir)


@router.delete("/{statement_id}", status_code=204)
def delete_statement(statement_id: int, session: SessionDep, uploads_dir: UploadsDirDep) -> None:
    ingest.delete_statement(session, uploads_dir, _get_statement(session, statement_id))
