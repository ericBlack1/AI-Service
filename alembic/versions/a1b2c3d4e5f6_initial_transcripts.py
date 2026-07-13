"""Initial transcripts table."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stt_transcripts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recording_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_path", sa.String(length=2048), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=True),
        sa.Column("transcript_text", sa.Text(), nullable=True),
        sa.Column("detected_language_probability", sa.Float(), nullable=True),
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("segments_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.String(length=512), nullable=True),
        sa.Column("call_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stt_transcripts_created_at", "stt_transcripts", ["created_at"])
    op.create_index("ix_stt_transcripts_recording_id", "stt_transcripts", ["recording_id"])
    op.create_index("ix_stt_transcripts_status", "stt_transcripts", ["status"])


def downgrade() -> None:
    op.drop_index("ix_stt_transcripts_status", table_name="stt_transcripts")
    op.drop_index("ix_stt_transcripts_recording_id", table_name="stt_transcripts")
    op.drop_index("ix_stt_transcripts_created_at", table_name="stt_transcripts")
    op.drop_table("stt_transcripts")
