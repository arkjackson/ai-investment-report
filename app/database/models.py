from datetime import date, datetime

from sqlalchemy import (
    String,
    Date,
    DateTime,
    Index,
    CheckConstraint
)
from sqlalchemy.testing.schema import mapped_column
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class ReportRun(Base):
    """일일 운용보고서 생성 실행 이력"""

    __tablename__ = "report_runs"

    run_id: Mapped[str] = mapped_column(String(32), primary_key=True)

    mode: Mapped[str] = mapped_column(String(10), nullable=False)

    report_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    error_type: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "mode IN ('sample', 'live')",
            name="ck_report_runs_mode"
        ),
        CheckConstraint(
            "status IN ("
            "'running', "
            "'validated_pending_review', "
            "'failed'"
            ")",
            name="ck_report_runs_status"
        ),
        Index(
            "ix_report_runs_mode_report_date",
            "mode",
            "report_date"
        )
    )