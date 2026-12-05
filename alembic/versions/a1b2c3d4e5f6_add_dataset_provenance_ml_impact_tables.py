"""add_dataset_provenance_ml_impact_tables

Revision ID: a1b2c3d4e5f6
Revises: 13b8699d6994
Create Date: 2026-12-05 23:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "13b8699d6994"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create dataset_records, verification_events, ml_training_runs, and impact_analysis_records."""
    op.create_table(
        "dataset_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("dataset_name", sa.String(length=200), nullable=False),
        sa.Column("input_method", sa.String(length=40), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_platform", sa.String(length=80), nullable=False),
        sa.Column("declared_origin", sa.Text(), nullable=True),
        sa.Column("publisher", sa.String(length=200), nullable=True),
        sa.Column("doi", sa.String(length=100), nullable=True),
        sa.Column("license", sa.String(length=200), nullable=True),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("retrieval_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("reference_sha256", sa.String(length=64), nullable=True),
        sa.Column("algorithm", sa.String(length=20), nullable=False),
        sa.Column("hash_generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("comparison_result", sa.String(length=50), nullable=False),
        sa.Column("verification_status", sa.String(length=50), nullable=False),
        sa.Column("is_integrity_compromised", sa.Boolean(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("columns_json", sa.Text(), nullable=True),
        sa.Column("declared_metadata_json", sa.Text(), nullable=True),
        sa.Column("observed_evidence_json", sa.Text(), nullable=True),
        sa.Column("storage_path", sa.String(length=255), nullable=False),
        sa.Column("parent_dataset_id", sa.String(length=64), nullable=True),
        sa.Column("neo4j_registered", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_id"),
    )
    op.create_index("ix_dataset_records_dataset_id", "dataset_records", ["dataset_id"], unique=True)
    op.create_index("ix_dataset_records_sha256_hash", "dataset_records", ["sha256_hash"], unique=False)
    op.create_index("ix_dataset_records_user_id", "dataset_records", ["user_id"], unique=False)

    op.create_table(
        "verification_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("computed_sha256", sa.String(length=64), nullable=False),
        sa.Column("reference_sha256", sa.String(length=64), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("details_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )
    op.create_index("ix_verification_events_dataset_id", "verification_events", ["dataset_id"], unique=False)
    op.create_index("ix_verification_events_event_id", "verification_events", ["event_id"], unique=True)
    op.create_index("ix_verification_events_user_id", "verification_events", ["user_id"], unique=False)

    op.create_table(
        "ml_training_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("model_version", sa.String(length=50), nullable=False),
        sa.Column("dataset_sha256", sa.String(length=64), nullable=False),
        sa.Column("target_column", sa.String(length=64), nullable=False),
        sa.Column("features_json", sa.Text(), nullable=False),
        sa.Column("dropped_leakage_columns_json", sa.Text(), nullable=False),
        sa.Column("preprocessing_notes", sa.Text(), nullable=True),
        sa.Column("hyperparameters_json", sa.Text(), nullable=False),
        sa.Column("mae", sa.Float(), nullable=False),
        sa.Column("rmse", sa.Float(), nullable=False),
        sa.Column("r2_score", sa.Float(), nullable=False),
        sa.Column("train_rows", sa.Integer(), nullable=False),
        sa.Column("test_rows", sa.Integer(), nullable=False),
        sa.Column("sample_predictions_json", sa.Text(), nullable=True),
        sa.Column("artifact_path", sa.String(length=255), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id"),
    )
    op.create_index("ix_ml_training_runs_dataset_id", "ml_training_runs", ["dataset_id"], unique=False)
    op.create_index("ix_ml_training_runs_run_id", "ml_training_runs", ["run_id"], unique=True)
    op.create_index("ix_ml_training_runs_user_id", "ml_training_runs", ["user_id"], unique=False)

    op.create_table(
        "impact_analysis_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("impact_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("root_node_type", sa.String(length=40), nullable=False),
        sa.Column("root_node_id", sa.String(length=128), nullable=False),
        sa.Column("affected_workflows_json", sa.Text(), nullable=True),
        sa.Column("affected_decisions_json", sa.Text(), nullable=True),
        sa.Column("traversed_edges_json", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("impact_id"),
    )
    op.create_index("ix_impact_analysis_records_impact_id", "impact_analysis_records", ["impact_id"], unique=True)
    op.create_index("ix_impact_analysis_records_root_node_id", "impact_analysis_records", ["root_node_id"], unique=False)
    op.create_index("ix_impact_analysis_records_user_id", "impact_analysis_records", ["user_id"], unique=False)


def downgrade() -> None:
    """Drop added tables."""
    op.drop_table("impact_analysis_records")
    op.drop_table("ml_training_runs")
    op.drop_table("verification_events")
    op.drop_table("dataset_records")
