import uuid
from sqlalchemy import String, DateTime, Integer, ForeignKey, JSON, Text, Boolean, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Matrix(Base):
    __tablename__ = "matrices"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id: Mapped[str] = mapped_column(String, ForeignKey("workspaces.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="idle")
    run_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workspace: Mapped["Workspace"] = relationship("Workspace", back_populates="matrices")
    questions: Mapped[list["Question"]] = relationship(
        "Question", back_populates="matrix", order_by="Question.col_order"
    )
    matrix_documents: Mapped[list["MatrixDocument"]] = relationship(
        "MatrixDocument", back_populates="matrix", order_by="MatrixDocument.row_order"
    )
    cells: Mapped[list["Cell"]] = relationship("Cell", back_populates="matrix")


class MatrixDocument(Base):
    __tablename__ = "matrix_documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    matrix_id: Mapped[str] = mapped_column(String, ForeignKey("matrices.id"), nullable=False)
    doc_id: Mapped[str] = mapped_column(String, ForeignKey("documents.id"), nullable=False)
    row_order: Mapped[int] = mapped_column(Integer, default=0)

    matrix: Mapped["Matrix"] = relationship("Matrix", back_populates="matrix_documents")
    document: Mapped["Document"] = relationship("Document")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    matrix_id: Mapped[str] = mapped_column(String, ForeignKey("matrices.id"), nullable=False)
    label: Mapped[str] = mapped_column(String, nullable=False)
    tag: Mapped[str | None] = mapped_column(String, nullable=True)
    col_type: Mapped[str] = mapped_column(String, default="text")
    col_order: Mapped[int] = mapped_column(Integer, default=0)
    budget: Mapped[int] = mapped_column(Integer, default=5)
    web_search: Mapped[bool] = mapped_column(Boolean, default=False)
    domain_context: Mapped[str | None] = mapped_column(String, nullable=True)
    expected_format: Mapped[str | None] = mapped_column(String, nullable=True)
    is_followup: Mapped[bool] = mapped_column(Boolean, default=False)

    matrix: Mapped["Matrix"] = relationship("Matrix", back_populates="questions")
    cells: Mapped[list["Cell"]] = relationship("Cell", back_populates="question")


class Cell(Base):
    __tablename__ = "cells"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    matrix_id: Mapped[str] = mapped_column(String, ForeignKey("matrices.id"), nullable=False)
    doc_id: Mapped[str] = mapped_column(String, ForeignKey("documents.id"), nullable=False)
    question_id: Mapped[str] = mapped_column(String, ForeignKey("questions.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, default="idle")
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    change: Mapped[str | None] = mapped_column(String, nullable=True)
    direction: Mapped[str | None] = mapped_column(String, nullable=True)
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    highlight: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String, nullable=True)
    agent_trace: Mapped[list] = mapped_column(JSON, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    matrix: Mapped["Matrix"] = relationship("Matrix", back_populates="cells")
    question: Mapped["Question"] = relationship("Question", back_populates="cells")
    steps: Mapped[list["AgentStep"]] = relationship(
        "AgentStep", back_populates="cell", order_by="AgentStep.step_index"
    )


class AgentStep(Base):
    __tablename__ = "agent_steps"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cell_id: Mapped[str] = mapped_column(String, ForeignKey("cells.id"), nullable=False)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    step_type: Mapped[str] = mapped_column(String, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    tool: Mapped[str | None] = mapped_column(String, nullable=True)
    params: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cell: Mapped["Cell"] = relationship("Cell", back_populates="steps")


class ExportJob(Base):
    __tablename__ = "export_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    matrix_id: Mapped[str] = mapped_column(String, ForeignKey("matrices.id"), nullable=False)
    format: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="pending")
    download_url: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
