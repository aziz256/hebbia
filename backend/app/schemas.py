from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


# Auth
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: str
    email: str
    name: str

    class Config:
        from_attributes = True


# Workspace
class WorkspaceCreate(BaseModel):
    name: str


class WorkspaceOut(BaseModel):
    id: str
    name: str
    created_at: datetime

    class Config:
        from_attributes = True


# Document
class DocumentOut(BaseModel):
    id: str
    filename: str
    page_count: int
    file_type: str
    parsed_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# Matrix
class QuestionCreate(BaseModel):
    label: str
    tag: Optional[str] = None
    col_type: str = "text"
    budget: int = 5
    web_search: bool = False
    domain_context: Optional[str] = None
    expected_format: Optional[str] = None
    is_followup: bool = False


class MatrixCreate(BaseModel):
    workspace_id: str
    name: str
    doc_ids: list[str] = []
    questions: list[QuestionCreate] = []


class QuestionOut(BaseModel):
    id: str
    label: str
    tag: Optional[str]
    col_type: str
    col_order: int
    budget: int

    class Config:
        from_attributes = True


class CellOut(BaseModel):
    id: str
    doc_id: str
    question_id: str
    status: str
    value: Optional[str]
    change: Optional[str]
    direction: Optional[str]
    label: Optional[str]
    page: Optional[int]
    excerpt: Optional[str]
    highlight: Optional[str]
    confidence: Optional[str]
    error_message: Optional[str]
    agent_trace: list = []
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class MatrixDocumentOut(BaseModel):
    id: str
    doc_id: str
    row_order: int

    class Config:
        from_attributes = True


class MatrixOut(BaseModel):
    id: str
    name: str
    status: str
    created_at: datetime
    questions: list[QuestionOut] = []
    matrix_documents: list[MatrixDocumentOut] = []
    cells: list[CellOut] = []

    class Config:
        from_attributes = True
