"""
ProofMesh — SQLAlchemy Relational Models

Defines database schemas for:
- Users (authentication & RBAC)
- Workflows (live AI workflow metadata & execution logs)
- Reports (analytical reports generated and owned by users)
- Uploads (customer-submitted provenance logs & audit artifacts)
- DatasetRecord / VerificationEventRecord / MLTrainingRun / ImpactAnalysisRecord
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Optional
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Float,
    DateTime,
    Text,
    ForeignKey,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def get_storage_root() -> Path:
    """Resolve configurable persistent storage directory for uploaded artifacts."""
    return Path(os.getenv("PROOFMESH_STORAGE_DIR", "uploads_storage"))


def get_reports_dir() -> Path:
    """Resolve configurable persistent directory for generated JSON/PDF reports."""
    base = os.getenv("PROOFMESH_STORAGE_DIR", "").strip()
    target = (Path(base) / "generated_reports") if base else Path("generated_reports")
    target.mkdir(parents=True, exist_ok=True)
    return target


def resolve_storage_path(raw_path: Optional[str], subdir: Optional[str] = None) -> Optional[Path]:
    """Locate a stored file across original relative path or configured storage root."""
    if not raw_path:
        return None
    candidate = Path(raw_path)
    if candidate.exists():
        return candidate
    root = get_storage_root()
    alt = (root / subdir / candidate.name) if subdir else (root / candidate.name)
    if alt.exists():
        return alt
    return candidate


def _safe_json_loads(raw_val, default=None):
    if not raw_val:
        return default
    try:
        return json.loads(raw_val)
    except Exception:
        return default


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    username = Column(String(50), nullable=False, unique=True, index=True)
    email = Column(String(254), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        String(20),
        nullable=False,
        default="user",
        server_default="user",
    )
    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )
    full_name = Column(String(100), nullable=True)
    google_sub = Column(String(128), nullable=True, unique=True, index=True)
    auth_provider = Column(String(32), nullable=False, default="email", server_default="email")
    has_password = Column(Boolean, nullable=False, default=True, server_default="1")
    tokens_invalid_before = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    workflows = relationship("Workflow", back_populates="owner", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="owner", cascade="all, delete-orphan")
    uploads = relationship("Upload", back_populates="owner", cascade="all, delete-orphan")
    dataset_records = relationship("DatasetRecord", back_populates="owner", cascade="all, delete-orphan")
    verification_events = relationship("VerificationEventRecord", back_populates="owner", cascade="all, delete-orphan")
    ml_training_runs = relationship("MLTrainingRun", back_populates="owner", cascade="all, delete-orphan")
    impact_records = relationship("ImpactAnalysisRecord", back_populates="owner", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'user')", name="check_user_role"),
        Index("ix_users_username_lower", "username"),
        Index("ix_users_email_lower", "email"),
    )

    def _effective_auth_state(self) -> tuple[bool, bool, str]:
        """Compute authoritative (has_password, google_linked, auth_provider) state."""
        is_oauth_placeholder = str(self.password_hash or "").startswith("oauth:")
        raw_has_pw = getattr(self, "has_password", None)
        has_pw = (not is_oauth_placeholder) and (True if raw_has_pw is None else bool(raw_has_pw))
        has_google = bool(getattr(self, "google_sub", None))
        raw_provider = (getattr(self, "auth_provider", None) or "").strip().lower()
        if has_google and has_pw:
            provider = "google_and_email"
        elif has_google or raw_provider == "google" or is_oauth_placeholder:
            provider = "google"
        else:
            provider = "email"
        return has_pw, has_google, provider

    def to_dict(self):
        """Serialize User instance to a safe dictionary without password hashes."""
        has_pw, has_google, provider = self._effective_auth_state()
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role": self.role,
            "is_active": 1 if self.is_active else 0,
            "full_name": self.full_name or self.username,
            "auth_provider": provider,
            "has_password": has_pw,
            "google_linked": has_google,
            "created_at": str(self.created_at) if self.created_at else "",
        }

    def __getitem__(self, key):
        """Enable dict-like access: user['id'], user['role'], user['password_hash'], etc."""
        if key == "password_hash":
            return self.password_hash
        if key == "google_sub":
            return self.google_sub
        if key == "tokens_invalid_before":
            return getattr(self, "tokens_invalid_before", None)
        d = self.to_dict()
        if key in d:
            return d[key]
        raise KeyError(key)

    def get(self, key, default=None):
        return self.to_dict().get(key, default)

    def keys(self):
        return self.to_dict().keys()

    def values(self):
        return self.to_dict().values()

    def items(self):
        return self.to_dict().items()

    def __repr__(self):
        return f"<User id={self.id} username='{self.username}' role='{self.role}'>"


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    workflow_id = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="pending", index=True)  # pending, running, completed, failed
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    execution_duration = Column(Float, nullable=True)  # in seconds
    error_message = Column(Text, nullable=True)
    results_summary = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="workflows")

    __table_args__ = (
        Index("ix_workflows_user_id_created", "user_id", "created_at"),
    )

    def to_dict(self):
        res_summary = None
        if self.results_summary:
            try:
                res_summary = json.loads(self.results_summary)
            except Exception:
                res_summary = self.results_summary

        return {
            "id": self.id,
            "workflow_id": self.workflow_id,
            "user_id": self.user_id,
            "workflow_name": self.workflow_name,
            "description": self.description or "",
            "status": self.status,
            "started_at": str(self.started_at) if self.started_at else None,
            "completed_at": str(self.completed_at) if self.completed_at else None,
            "execution_duration": round(self.execution_duration, 2) if self.execution_duration else None,
            "error_message": self.error_message,
            "results_summary": res_summary,
            "created_at": str(self.created_at) if self.created_at else "",
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    report_id = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workflow_id = Column(String(64), nullable=True, index=True)
    report_type = Column(String(50), nullable=False, index=True)
    report_name = Column(String(150), nullable=False)
    safe_file_reference = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="reports")

    def to_dict(self):
        return {
            "id": self.id,
            "report_id": self.report_id,
            "user_id": self.user_id,
            "workflow_id": self.workflow_id,
            "report_type": self.report_type,
            "report_name": self.report_name,
            "safe_file_reference": self.safe_file_reference,
            "created_at": str(self.created_at) if self.created_at else "",
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


class Upload(Base):
    __tablename__ = "uploads"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    upload_id = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)  # json, jsonl, csv, txt, zip
    storage_reference = Column(String(255), nullable=False)
    processing_status = Column(String(30), nullable=False, default="pending", index=True)  # pending, processed, failed
    total_agents = Column(Integer, default=0)
    total_workflows = Column(Integer, default=0)
    total_events = Column(Integer, default=0)
    validation_summary = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="uploads")

    def to_dict(self):
        val_summary = None
        if self.validation_summary:
            try:
                val_summary = json.loads(self.validation_summary)
            except Exception:
                val_summary = self.validation_summary

        resolved = resolve_storage_path(self.storage_reference)
        return {
            "id": self.id,
            "upload_id": self.upload_id,
            "user_id": self.user_id,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "storage_reference": self.storage_reference,
            "file_available": bool(resolved and resolved.exists()),
            "processing_status": self.processing_status,
            "total_agents": self.total_agents,
            "total_workflows": self.total_workflows,
            "total_events": self.total_events,
            "validation_summary": val_summary,
            "created_at": str(self.created_at) if self.created_at else "",
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    revoked_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "token_hash": self.token_hash,
            "user_id": self.user_id,
            "revoked_at": str(self.revoked_at) if self.revoked_at else "",
            "expires_at": str(self.expires_at) if self.expires_at else "",
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_scope = Column(String(16), nullable=False, default="user", index=True)  # 'user' | 'admin'
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "token_hash": self.token_hash,
            "user_id": self.user_id,
            "role_scope": self.role_scope,
            "created_at": str(self.created_at) if self.created_at else "",
            "expires_at": str(self.expires_at) if self.expires_at else "",
            "used_at": str(self.used_at) if self.used_at else None,
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


class DatasetRecord(Base):
    __tablename__ = "dataset_records"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    dataset_id = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_name = Column(String(200), nullable=False)
    input_method = Column(String(40), nullable=False, default="file_upload")
    source_url = Column(Text, nullable=True)
    source_type = Column(String(40), nullable=False, default="LOCAL_UPLOAD")
    source_platform = Column(String(80), nullable=False, default="Local Upload")
    declared_origin = Column(Text, nullable=True)
    publisher = Column(String(200), nullable=True)
    doi = Column(String(100), nullable=True)
    license = Column(String(200), nullable=True)
    version = Column(String(64), nullable=True)
    retrieval_timestamp = Column(DateTime(timezone=True), nullable=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)
    file_size = Column(Integer, nullable=False, default=0)
    sha256_hash = Column(String(64), nullable=False, index=True)
    reference_sha256 = Column(String(64), nullable=True)
    algorithm = Column(String(20), nullable=False, default="SHA-256")
    hash_generated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    comparison_result = Column(String(50), nullable=False, default="SOURCE_NOT_PROVIDED")
    verification_status = Column(String(50), nullable=False, default="SOURCE_NOT_PROVIDED")
    is_integrity_compromised = Column(Boolean, nullable=False, default=False)
    row_count = Column(Integer, nullable=True)
    column_count = Column(Integer, nullable=True)
    columns_json = Column(Text, nullable=True)
    declared_metadata_json = Column(Text, nullable=True)
    observed_evidence_json = Column(Text, nullable=True)
    storage_path = Column(String(255), nullable=False)
    parent_dataset_id = Column(String(64), nullable=True, index=True)
    neo4j_registered = Column(Boolean, nullable=False, default=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="dataset_records")

    def to_dict(self):
        resolved = resolve_storage_path(self.storage_path, subdir="analyzer_datasets")
        return {
            "id": self.id,
            "dataset_id": self.dataset_id,
            "user_id": self.user_id,
            "dataset_name": self.dataset_name,
            "input_method": self.input_method,
            "source_url": self.source_url,
            "source_type": self.source_type,
            "source_platform": self.source_platform,
            "declared_origin": self.declared_origin,
            "publisher": self.publisher,
            "doi": self.doi,
            "license": self.license,
            "version": self.version,
            "retrieval_timestamp": str(self.retrieval_timestamp) if self.retrieval_timestamp else None,
            "filename": self.filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "sha256_hash": self.sha256_hash,
            "reference_sha256": self.reference_sha256,
            "algorithm": self.algorithm,
            "hash_generated_at": str(self.hash_generated_at) if self.hash_generated_at else None,
            "comparison_result": self.comparison_result,
            "verification_status": self.verification_status,
            "is_integrity_compromised": bool(self.is_integrity_compromised),
            "row_count": self.row_count,
            "column_count": self.column_count,
            "columns": _safe_json_loads(self.columns_json, []),
            "declared_metadata": _safe_json_loads(self.declared_metadata_json, {}),
            "observed_evidence": _safe_json_loads(self.observed_evidence_json, {}),
            "storage_path": self.storage_path,
            "file_available": bool(resolved and resolved.exists()),
            "parent_dataset_id": self.parent_dataset_id,
            "neo4j_registered": bool(self.neo4j_registered),
            "created_at": str(self.created_at) if self.created_at else "",
        }


class VerificationEventRecord(Base):
    __tablename__ = "verification_events"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    event_id = Column(String(64), nullable=False, unique=True, index=True)
    dataset_id = Column(String(64), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(60), nullable=False)
    status = Column(String(50), nullable=False)
    computed_sha256 = Column(String(64), nullable=False)
    reference_sha256 = Column(String(64), nullable=True)
    source_url = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="verification_events")

    def to_dict(self):
        return {
            "id": self.id,
            "event_id": self.event_id,
            "dataset_id": self.dataset_id,
            "user_id": self.user_id,
            "event_type": self.event_type,
            "status": self.status,
            "computed_sha256": self.computed_sha256,
            "reference_sha256": self.reference_sha256,
            "source_url": self.source_url,
            "explanation": self.explanation,
            "details": _safe_json_loads(self.details_json, {}),
            "created_at": str(self.created_at) if self.created_at else "",
        }


class MLTrainingRun(Base):
    __tablename__ = "ml_training_runs"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    run_id = Column(String(64), nullable=False, unique=True, index=True)
    dataset_id = Column(String(64), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name = Column(String(100), nullable=False, default="RandomForestRegressor")
    model_version = Column(String(50), nullable=False, default="v1.0.0")
    dataset_sha256 = Column(String(64), nullable=False)
    target_column = Column(String(64), nullable=False, default="cnt")
    features_json = Column(Text, nullable=False)
    dropped_leakage_columns_json = Column(Text, nullable=False)
    preprocessing_notes = Column(Text, nullable=True)
    hyperparameters_json = Column(Text, nullable=False)
    mae = Column(Float, nullable=False)
    rmse = Column(Float, nullable=False)
    r2_score = Column(Float, nullable=False)
    train_rows = Column(Integer, nullable=False)
    test_rows = Column(Integer, nullable=False)
    sample_predictions_json = Column(Text, nullable=True)
    artifact_path = Column(String(255), nullable=False)
    trained_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="ml_training_runs")

    def to_dict(self):
        resolved_artifact = resolve_storage_path(self.artifact_path, subdir="ml_models")
        return {
            "id": self.id,
            "run_id": self.run_id,
            "dataset_id": self.dataset_id,
            "user_id": self.user_id,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "dataset_sha256": self.dataset_sha256,
            "target_column": self.target_column,
            "features": _safe_json_loads(self.features_json, []),
            "dropped_leakage_columns": _safe_json_loads(self.dropped_leakage_columns_json, []),
            "preprocessing_notes": self.preprocessing_notes,
            "hyperparameters": _safe_json_loads(self.hyperparameters_json, {}),
            "metrics": {
                "mae": round(self.mae, 4),
                "rmse": round(self.rmse, 4),
                "r2": round(self.r2_score, 4),
            },
            "train_rows": self.train_rows,
            "test_rows": self.test_rows,
            "sample_predictions": _safe_json_loads(self.sample_predictions_json, []),
            "artifact_path": self.artifact_path,
            "artifact_available": bool(resolved_artifact and resolved_artifact.exists()),
            "trained_at": str(self.trained_at) if self.trained_at else "",
        }


class ImpactAnalysisRecord(Base):
    __tablename__ = "impact_analysis_records"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    impact_id = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    root_node_type = Column(String(40), nullable=False)
    root_node_id = Column(String(128), nullable=False, index=True)
    affected_workflows_json = Column(Text, nullable=True)
    affected_decisions_json = Column(Text, nullable=True)
    traversed_edges_json = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = relationship("User", back_populates="impact_records")

    def to_dict(self):
        return {
            "id": self.id,
            "impact_id": self.impact_id,
            "user_id": self.user_id,
            "root_node_type": self.root_node_type,
            "root_node_id": self.root_node_id,
            "affected_workflows": _safe_json_loads(self.affected_workflows_json, []),
            "affected_decisions": _safe_json_loads(self.affected_decisions_json, []),
            "traversed_edges": _safe_json_loads(self.traversed_edges_json, []),
            "summary": self.summary,
            "created_at": str(self.created_at) if self.created_at else "",
        }


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    log_id = Column(String(64), nullable=False, unique=True, index=True)
    actor_user_id = Column(Integer, nullable=True, index=True)
    actor_email = Column(String(254), nullable=True)
    action = Column(String(80), nullable=False, index=True)
    target_user_id = Column(Integer, nullable=True)
    ip_address = Column(String(64), nullable=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "log_id": self.log_id,
            "actor_user_id": self.actor_user_id,
            "actor_email": self.actor_email,
            "action": self.action,
            "target_user_id": self.target_user_id,
            "ip_address": self.ip_address,
            "details": _safe_json_loads(self.details_json, {}),
            "created_at": str(self.created_at) if self.created_at else "",
        }
