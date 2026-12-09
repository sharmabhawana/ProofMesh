"""
ProofMesh — Universal Data Source Traceability Architecture

Tracks the complete origin and lifecycle of data regardless of where it is obtained:
- GITHUB
- KAGGLE
- HUGGINGFACE
- GOOGLE_DRIVE
- DROPBOX
- WEBSITE
- REST_API
- DATABASE
- LOCAL_UPLOAD
- UNKNOWN

Distinguishes Source Attribution from Content Verification:
- CONTENT MATCHED: Exact byte-for-byte SHA-256 match with retrievable remote source.
- CONTENT MISMATCH: Remote source exists, but SHA-256 digest differs from uploaded bytes.
- SOURCE VERIFIED: Source identity/endpoint independently verified (e.g., API query, live DB snapshot).
- SOURCE DECLARED: Source origin metadata declared by user, but not independently verified.
- SOURCE NOT ACCESSIBLE: Remote source cannot be accessed (404, auth required, rate limit, timeout).
- SOURCE UNKNOWN: Local file or information with no origin declared.
- VERIFICATION NOT SUPPORTED: Source platform/method does not support remote byte-matching.
"""

import hashlib
import json
import os
import re
import urllib.request
import urllib.error
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from security_utils import safe_fetch_url, SecurityValidationError

MAX_REMOTE_DOWNLOAD_BYTES = 10 * 1024 * 1024  # 10 MB limit for remote download
REMOTE_REQUEST_TIMEOUT = 5.0  # 5 seconds timeout


def calculate_sha256(data: bytes) -> str:
    """Compute deterministic SHA-256 hex digest of binary content."""
    return hashlib.sha256(data).hexdigest()


# =====================================================================
# 1. UNIVERSAL SOURCE TYPES & VERIFICATION STATUSES
# =====================================================================

class SourceType:
    GITHUB = "GITHUB"
    KAGGLE = "KAGGLE"
    HUGGINGFACE = "HUGGINGFACE"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    DROPBOX = "DROPBOX"
    WEBSITE = "WEBSITE"
    REST_API = "REST_API"
    DATABASE = "DATABASE"
    LOCAL_UPLOAD = "LOCAL_UPLOAD"
    UNKNOWN = "UNKNOWN"

    ALL_TYPES = [
        GITHUB, KAGGLE, HUGGINGFACE, GOOGLE_DRIVE, DROPBOX,
        WEBSITE, REST_API, DATABASE, LOCAL_UPLOAD, UNKNOWN
    ]


class VerificationStatus:
    CONTENT_MATCHED = "CONTENT MATCHED"
    CONTENT_MISMATCH = "CONTENT MISMATCH"
    SOURCE_VERIFIED = "SOURCE VERIFIED"
    SOURCE_DECLARED = "SOURCE DECLARED"
    SOURCE_NOT_ACCESSIBLE = "SOURCE NOT ACCESSIBLE"
    SOURCE_UNKNOWN = "SOURCE UNKNOWN"
    VERIFICATION_NOT_SUPPORTED = "VERIFICATION NOT SUPPORTED"
    SOURCE_INFORMATION_MISSING = "SOURCE INFORMATION MISSING"  # Backward compatibility alias


# =====================================================================
# 2. BASE CONNECTOR INTERFACE
# =====================================================================

class BaseSourceConnector(ABC):
    """Abstract base class for all modular source connectors."""

    @abstractmethod
    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Check if this connector handles the given URL or metadata."""
        pass

    @abstractmethod
    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Extract structured coordinates (owner, repo, file path, ID, etc.)."""
        pass

    def retrieve_remote_bytes(
        self, parsed: Dict[str, Any], timeout_sec: float = REMOTE_REQUEST_TIMEOUT, max_bytes: int = MAX_REMOTE_DOWNLOAD_BYTES
    ) -> Tuple[Optional[bytes], Optional[str]]:
        """Download remote bytes if retrievable. Default returns not supported."""
        return None, "Direct byte retrieval not supported or permitted without credentials for this source."

    @abstractmethod
    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        """Perform source attribution and content verification."""
        pass


# =====================================================================
# 3. MODULAR CONNECTOR IMPLEMENTATIONS
# =====================================================================

class GitHubConnector(BaseSourceConnector):
    """Connector for GitHub repository and raw file sources."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        u = url.lower().strip()
        return "github.com" in u or "raw.githubusercontent.com" in u

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cleaned = (url or "").strip()
        raw_url = None
        owner = None
        repo = None
        branch_or_commit = "main"
        file_path = None

        raw_match = re.match(
            r"^https?://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$",
            cleaned, re.IGNORECASE
        )
        if raw_match:
            owner, repo, branch_or_commit, file_path = raw_match.groups()
            raw_url = cleaned

        blob_match = re.match(
            r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$",
            cleaned, re.IGNORECASE
        )
        if blob_match:
            owner, repo, branch_or_commit, file_path = blob_match.groups()
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch_or_commit}/{file_path}"

        repo_match = re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE)
        if repo_match and not file_path:
            owner, repo = repo_match.groups()

        return {
            "source_type": SourceType.GITHUB,
            "source_platform": "GitHub",
            "owner": owner,
            "repo": repo,
            "branch_or_commit": branch_or_commit,
            "file_path": file_path,
            "raw_url": raw_url,
            "repo_url": f"https://github/{owner}/{repo}" if (owner and repo) else cleaned,
        }

    def retrieve_remote_bytes(
        self, parsed: Dict[str, Any], timeout_sec: float = REMOTE_REQUEST_TIMEOUT, max_bytes: int = MAX_REMOTE_DOWNLOAD_BYTES
    ) -> Tuple[Optional[bytes], Optional[str]]:
        raw_url = parsed.get("raw_url")
        if not raw_url:
            return None, "Missing exact GitHub file path for remote byte retrieval."
        headers = {
            "User-Agent": "ProofMesh-Universal-Verifier/1.0",
            "Accept": "text/plain, application/json, text/csv, */*",
        }
        try:
            content, _, _, _ = safe_fetch_url(
                raw_url, max_bytes=max_bytes, timeout=timeout_sec, headers=headers
            )
            return content, None
        except SecurityValidationError as sec_err:
            return None, f"GitHub URL rejected by security policy: {sec_err}"
        except Exception as exc:
            err_str = str(exc)
            if "HTTP 404" in err_str:
                return None, "Remote file not found (HTTP 404) on GitHub. Check path, branch, or commit."
            return None, f"GitHub retrieval failure: {err_str}"

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        parsed = self.parse_source(url or meta.get("github_file_url") or meta.get("source_url") or "")
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        version = meta.get("dataset_version") or parsed.get("branch_or_commit") or "v1.0.0"

        file_path = meta.get("file_path_in_repo") or parsed.get("file_path")
        if not file_path:
            return {
                "source_id": f"src_gh_{parsed.get('owner') or 'unknown'}",
                "source_type": SourceType.GITHUB,
                "source_platform": "GitHub",
                "source_url": url,
                "original_filename": uploaded_filename,
                "dataset_name": meta.get("dataset_name") or uploaded_filename,
                "dataset_version": version,
                "owner_or_repository": f"{parsed.get('owner')}/{parsed.get('repo')}" if parsed.get("owner") else "GitHub User",
                "retrieval_timestamp": now_iso,
                "retrieval_method": "USER_DECLARED_UPLOAD",
                "supplied_by_user": meta.get("supplied_by_user", "local_user"),
                "source_metadata": meta,
                "uploaded_file_sha256": uploaded_sha256,
                "content_sha256": uploaded_sha256,
                "remote_file_sha256": None,
                "github_repo_url": parsed.get("repo_url"),
                "github_file_url": url,
                "file_path_in_repo": None,
                "branch_or_commit_sha": parsed.get("branch_or_commit"),
                "repo_owner": parsed.get("owner"),
                "repo_name": parsed.get("repo"),
                "license": meta.get("license", "Not Specified"),
                "verification_status": VerificationStatus.SOURCE_DECLARED,
                "verification_timestamp": now_iso,
                "match_result": False,
                "provenance_confidence": 60,
                "explanation": "GitHub repository declared, but exact file path is missing for remote byte verification.",
            }

        # Retrieve remote file bytes
        if remote_bytes_override is not None:
            remote_bytes = remote_bytes_override
            err_msg = None
        else:
            remote_bytes, err_msg = self.retrieve_remote_bytes(parsed)

        if remote_bytes is None:
            return {
                "source_id": f"src_gh_{parsed.get('owner') or 'unknown'}",
                "source_type": SourceType.GITHUB,
                "source_platform": "GitHub",
                "source_url": url,
                "original_filename": uploaded_filename,
                "dataset_name": meta.get("dataset_name") or uploaded_filename,
                "dataset_version": version,
                "owner_or_repository": f"{parsed.get('owner')}/{parsed.get('repo')}" if parsed.get("owner") else "GitHub User",
                "retrieval_timestamp": now_iso,
                "retrieval_method": "REMOTE_FETCH_ATTEMPTED",
                "supplied_by_user": meta.get("supplied_by_user", "local_user"),
                "source_metadata": meta,
                "uploaded_file_sha256": uploaded_sha256,
                "content_sha256": uploaded_sha256,
                "remote_file_sha256": None,
                "github_repo_url": parsed.get("repo_url"),
                "github_file_url": url,
                "file_path_in_repo": file_path,
                "branch_or_commit_sha": parsed.get("branch_or_commit"),
                "repo_owner": parsed.get("owner"),
                "repo_name": parsed.get("repo"),
                "license": meta.get("license", "Not Specified"),
                "verification_status": VerificationStatus.SOURCE_NOT_ACCESSIBLE,
                "verification_timestamp": now_iso,
                "match_result": False,
                "provenance_confidence": 40,
                "explanation": f"Unable to access remote GitHub file: {err_msg}",
            }

        remote_sha256 = calculate_sha256(remote_bytes)
        is_match = (uploaded_sha256.lower() == remote_sha256.lower())
        status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH

        return {
            "source_id": f"src_gh_{parsed.get('owner') or 'unknown'}",
            "source_type": SourceType.GITHUB,
            "source_platform": "GitHub",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or uploaded_filename,
            "dataset_version": version,
            "owner_or_repository": f"{parsed.get('owner')}/{parsed.get('repo')}",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "DIRECT_BYTE_DOWNLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "github_repo_url": parsed.get("repo_url"),
            "github_file_url": url,
            "file_path_in_repo": file_path,
            "branch_or_commit_sha": parsed.get("branch_or_commit"),
            "repo_owner": parsed.get("owner"),
            "repo_name": parsed.get("repo"),
            "license": meta.get("license", "Not Specified"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": 100 if is_match else 50,
            "explanation": (
                f"Cryptographic byte match confirmed with GitHub '{file_path}' (ref: {parsed.get('branch_or_commit')})."
                if is_match else
                f"Content mismatch detected! Uploaded SHA-256 ({uploaded_sha256[:12]}...) differs from remote GitHub SHA-256 ({remote_sha256[:12]}...)."
            ),
        }


class HuggingFaceConnector(BaseSourceConnector):
    """Connector for Hugging Face Datasets."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        return "huggingface.co" in url.lower()

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cleaned = (url or "").strip()
        match = re.match(r"^https?://huggingface\.co/datasets/([^/]+)/([^/]+)(?:/resolve/([^/]+)/(.+))?", cleaned, re.IGNORECASE)
        owner, repo, rev, path = None, None, "main", None
        raw_url = None
        if match:
            owner = match.group(1)
            repo = match.group(2)
            rev = match.group(3) or "main"
            path = match.group(4)
            if path:
                raw_url = f"https://huggingface.co/datasets/{owner}/{repo}/resolve/{rev}/{path}"

        return {
            "source_type": SourceType.HUGGINGFACE,
            "source_platform": "Hugging Face",
            "owner": owner,
            "repo": repo,
            "revision": rev,
            "file_path": path,
            "raw_url": raw_url,
            "url": cleaned,
        }

    def retrieve_remote_bytes(
        self, parsed: Dict[str, Any], timeout_sec: float = REMOTE_REQUEST_TIMEOUT, max_bytes: int = MAX_REMOTE_DOWNLOAD_BYTES
    ) -> Tuple[Optional[bytes], Optional[str]]:
        raw_url = parsed.get("raw_url")
        if not raw_url:
            return None, "Hugging Face dataset declared at repository level; exact file path not specified."
        headers = {"User-Agent": "ProofMesh-Universal-Verifier/1.0"}
        try:
            content, _, _, _ = safe_fetch_url(
                raw_url, max_bytes=max_bytes, timeout=timeout_sec, headers=headers
            )
            return content, None
        except SecurityValidationError as sec_err:
            return None, f"Hugging Face URL rejected by security policy: {sec_err}"
        except Exception as exc:
            return None, f"Hugging Face retrieval failure: {str(exc)}"

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        parsed = self.parse_source(url or meta.get("source_url") or "")
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        owner = parsed.get("owner") or "hf_user"
        repo = parsed.get("repo") or "dataset"

        if remote_bytes_override is not None:
            remote_bytes = remote_bytes_override
            err_msg = None
        else:
            remote_bytes, err_msg = self.retrieve_remote_bytes(parsed)

        if remote_bytes is not None:
            remote_sha256 = calculate_sha256(remote_bytes)
            is_match = (uploaded_sha256.lower() == remote_sha256.lower())
            status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH
            confidence = 95 if is_match else 50
            explanation = f"Hugging Face file retrieved and verified: {'MATCH' if is_match else 'MISMATCH'}."
        else:
            remote_sha256 = None
            is_match = False
            status = VerificationStatus.SOURCE_DECLARED
            confidence = 70
            explanation = f"Hugging Face dataset origin declared ({owner}/{repo}). Remote byte verification: {err_msg}."

        return {
            "source_id": f"src_hf_{owner}_{repo}",
            "source_type": SourceType.HUGGINGFACE,
            "source_platform": "Hugging Face",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or repo,
            "dataset_version": meta.get("dataset_version") or parsed.get("revision") or "main",
            "owner_or_repository": f"{owner}/{repo}",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "DIRECT_BYTE_DOWNLOAD" if remote_bytes else "USER_DECLARED_UPLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "license": meta.get("license", "OpenRAIL / Apache"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": confidence,
            "explanation": explanation,
        }


class KaggleConnector(BaseSourceConnector):
    """Connector for Kaggle Datasets and Competitions."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        return "kaggle.com" in url.lower()

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cleaned = (url or "").strip()
        match = re.match(r"^https?://(?:www\.)?kaggle\.com/(?:datasets|competitions)/([^/]+)/([^/]+)", cleaned, re.IGNORECASE)
        owner, dataset_slug = None, None
        if match:
            owner, dataset_slug = match.groups()
        return {
            "source_type": SourceType.KAGGLE,
            "source_platform": "Kaggle",
            "owner": owner,
            "dataset_slug": dataset_slug,
            "url": cleaned,
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        parsed = self.parse_source(url or meta.get("source_url") or "")
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        owner = parsed.get("owner") or "kaggle_creator"
        slug = parsed.get("dataset_slug") or "benchmark"

        if remote_bytes_override is not None:
            remote_sha256 = calculate_sha256(remote_bytes_override)
            is_match = (uploaded_sha256.lower() == remote_sha256.lower())
            status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH
            confidence = 95 if is_match else 50
            explanation = "Kaggle dataset content compared with authenticated snapshot."
        else:
            remote_sha256 = None
            is_match = False
            status = VerificationStatus.SOURCE_DECLARED
            confidence = 70
            explanation = (
                f"Kaggle source declared ({owner}/{slug}). Direct automated download requires "
                "Kaggle API key (`kaggle.json`); dataset metadata registered and fingerprinted."
            )

        return {
            "source_id": f"src_kaggle_{owner}_{slug}",
            "source_type": SourceType.KAGGLE,
            "source_platform": "Kaggle",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or slug,
            "dataset_version": meta.get("dataset_version") or "v1",
            "owner_or_repository": f"{owner}/{slug}",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "USER_DECLARED_UPLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "license": meta.get("license", "CC-BY / Community"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": confidence,
            "explanation": explanation,
        }


class GoogleDriveConnector(BaseSourceConnector):
    """Connector for Google Drive shared links."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        u = url.lower()
        return "drive.google.com" in u or "docs.google.com" in u

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cleaned = (url or "").strip()
        match = re.search(r"/d/([a-zA-Z0-9_-]+)", cleaned)
        file_id = match.group(1) if match else None
        return {
            "source_type": SourceType.GOOGLE_DRIVE,
            "source_platform": "Google Drive",
            "file_id": file_id,
            "url": cleaned,
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        parsed = self.parse_source(url or meta.get("source_url") or "")
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        file_id = parsed.get("file_id") or "unspecified_file_id"

        if remote_bytes_override is not None:
            remote_sha256 = calculate_sha256(remote_bytes_override)
            is_match = (uploaded_sha256.lower() == remote_sha256.lower())
            status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH
            confidence = 90 if is_match else 50
            explanation = "Google Drive remote snapshot verified."
        else:
            remote_sha256 = None
            is_match = False
            status = VerificationStatus.SOURCE_DECLARED
            confidence = 65
            explanation = (
                f"Google Drive source declared (File ID: {file_id}). "
                "Automated direct download requires public export permission or Google OAuth; metadata fingerprinted."
            )

        return {
            "source_id": f"src_gdrive_{file_id[:16]}",
            "source_type": SourceType.GOOGLE_DRIVE,
            "source_platform": "Google Drive",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or uploaded_filename,
            "dataset_version": meta.get("dataset_version") or "v1.0",
            "owner_or_repository": meta.get("owner") or "Google Drive Shared File",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "USER_DECLARED_UPLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "license": meta.get("license", "Proprietary / Shared"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": confidence,
            "explanation": explanation,
        }


class DropboxConnector(BaseSourceConnector):
    """Connector for Dropbox shared links."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        return "dropbox.com" in url.lower()

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            "source_type": SourceType.DROPBOX,
            "source_platform": "Dropbox",
            "url": (url or "").strip(),
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()

        if remote_bytes_override is not None:
            remote_sha256 = calculate_sha256(remote_bytes_override)
            is_match = (uploaded_sha256.lower() == remote_sha256.lower())
            status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH
            confidence = 90
            explanation = "Dropbox remote file byte comparison completed."
        else:
            remote_sha256 = None
            is_match = False
            status = VerificationStatus.SOURCE_DECLARED
            confidence = 65
            explanation = "Dropbox source reference declared. Metadata recorded and fingerprinted."

        return {
            "source_id": f"src_dropbox_{hashlib.md5((url or '').encode()).hexdigest()[:10]}",
            "source_type": SourceType.DROPBOX,
            "source_platform": "Dropbox",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or uploaded_filename,
            "dataset_version": meta.get("dataset_version") or "v1.0",
            "owner_or_repository": "Dropbox Shared File",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "USER_DECLARED_UPLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "license": meta.get("license", "Proprietary"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": confidence,
            "explanation": explanation,
        }


class WebsiteConnector(BaseSourceConnector):
    """Connector for public websites and web resources."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        if not url:
            return False
        u = url.lower()
        return u.startswith("http://") or u.startswith("https://")

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            "source_type": SourceType.WEBSITE,
            "source_platform": "Website",
            "url": (url or "").strip(),
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()

        if remote_bytes_override is not None:
            remote_sha256 = calculate_sha256(remote_bytes_override)
            is_match = (uploaded_sha256.lower() == remote_sha256.lower())
            status = VerificationStatus.CONTENT_MATCHED if is_match else VerificationStatus.CONTENT_MISMATCH
            confidence = 85
            explanation = "Website remote content comparison completed."
        else:
            remote_sha256 = None
            is_match = False
            status = VerificationStatus.SOURCE_DECLARED
            confidence = 65
            explanation = f"Public web source declared ({url}). Content fingerprinted with SHA-256."

        return {
            "source_id": f"src_web_{hashlib.md5((url or '').encode()).hexdigest()[:10]}",
            "source_type": SourceType.WEBSITE,
            "source_platform": "Website",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or uploaded_filename,
            "dataset_version": meta.get("dataset_version") or "v1.0",
            "owner_or_repository": meta.get("owner") or "Web Publisher",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "USER_DECLARED_UPLOAD",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": remote_sha256,
            "license": meta.get("license", "Web Terms"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": is_match,
            "provenance_confidence": confidence,
            "explanation": explanation,
        }


class RestApiConnector(BaseSourceConnector):
    """Connector for external REST APIs and JSON endpoints."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        meta = metadata or {}
        if meta.get("source_type") == SourceType.REST_API:
            return True
        if not url:
            return False
        return "/api/" in url.lower() or "endpoint" in url.lower()

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            "source_type": SourceType.REST_API,
            "source_platform": "REST API",
            "url": (url or "").strip(),
            "endpoint": url,
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()

        return {
            "source_id": f"src_api_{hashlib.md5((url or '').encode()).hexdigest()[:10]}",
            "source_type": SourceType.REST_API,
            "source_platform": "REST API",
            "source_url": url,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or "API Snapshot",
            "dataset_version": meta.get("dataset_version") or now_iso,
            "owner_or_repository": meta.get("api_provider") or "API Service",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "API_QUERY",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": calculate_sha256(remote_bytes_override) if remote_bytes_override else None,
            "license": meta.get("license", "API Terms of Service"),
            "verification_status": VerificationStatus.SOURCE_VERIFIED if meta.get("endpoint_verified") else VerificationStatus.SOURCE_DECLARED,
            "verification_timestamp": now_iso,
            "match_result": False,
            "provenance_confidence": 80 if meta.get("endpoint_verified") else 65,
            "explanation": f"REST API source registered. Endpoint: '{url}'. Payload SHA-256 hashed.",
        }


class DatabaseConnector(BaseSourceConnector):
    """Connector for SQL/NoSQL databases and data warehouse snapshots."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        meta = metadata or {}
        if meta.get("source_type") == SourceType.DATABASE:
            return True
        if not url:
            return False
        u = url.lower()
        return any(u.startswith(p) for p in ["postgresql://", "postgres://", "mysql://", "sqlite://", "mongodb://", "neo4j://"])

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        # Redact credentials strictly!
        cleaned = (url or "").strip()
        sanitized = re.sub(r"://([^:@]+):([^@]+)@", r"://\1:***@", cleaned)
        return {
            "source_type": SourceType.DATABASE,
            "source_platform": "Database",
            "sanitized_url": sanitized,
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        table_name = meta.get("table_name") or meta.get("query") or "dataset_export"
        sanitized_uri = self.parse_source(url or "").get("sanitized_url")

        return {
            "source_id": f"src_db_{hashlib.md5((sanitized_uri or table_name).encode()).hexdigest()[:10]}",
            "source_type": SourceType.DATABASE,
            "source_platform": "Database",
            "source_url": sanitized_uri,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or f"DB Export: {table_name}",
            "dataset_version": meta.get("dataset_version") or now_iso,
            "owner_or_repository": "Database Cluster",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "DATABASE_SNAPSHOT",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": None,
            "license": "Internal / Enterprise",
            "verification_status": VerificationStatus.SOURCE_VERIFIED if meta.get("connection_verified") else VerificationStatus.SOURCE_DECLARED,
            "verification_timestamp": now_iso,
            "match_result": False,
            "provenance_confidence": 85 if meta.get("connection_verified") else 70,
            "explanation": f"Database snapshot registered from '{table_name}'. Password credentials redacted.",
        }


class LocalUploadConnector(BaseSourceConnector):
    """Fallback connector for local file uploads with declared or unknown origin."""

    def identify(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        return True  # Fallback for all other inputs

    def parse_source(self, url: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return {
            "source_type": SourceType.LOCAL_UPLOAD if (metadata and metadata.get("declared_origin")) else SourceType.UNKNOWN,
            "source_platform": "Local Upload",
        }

    def verify(
        self,
        uploaded_bytes: bytes,
        uploaded_filename: str,
        url: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        remote_bytes_override: Optional[bytes] = None,
    ) -> Dict[str, Any]:
        meta = metadata or {}
        uploaded_sha256 = calculate_sha256(uploaded_bytes)
        now_iso = datetime.now(timezone.utc).isoformat()
        has_declared_origin = bool(meta.get("declared_origin") or meta.get("source_description") or meta.get("dataset_name"))

        status = VerificationStatus.SOURCE_DECLARED if has_declared_origin else VerificationStatus.SOURCE_UNKNOWN
        confidence = 60 if has_declared_origin else 40

        return {
            "source_id": f"src_local_{uploaded_sha256[:10]}",
            "source_type": SourceType.LOCAL_UPLOAD if has_declared_origin else SourceType.UNKNOWN,
            "source_platform": "Local Upload",
            "source_url": None,
            "original_filename": uploaded_filename,
            "dataset_name": meta.get("dataset_name") or uploaded_filename,
            "dataset_version": meta.get("dataset_version") or "v1.0.0",
            "owner_or_repository": meta.get("declared_origin") or "User Supplied",
            "retrieval_timestamp": now_iso,
            "retrieval_method": "USER_DECLARED_UPLOAD" if has_declared_origin else "LOCAL_INGESTION",
            "supplied_by_user": meta.get("supplied_by_user", "local_user"),
            "source_metadata": meta,
            "uploaded_file_sha256": uploaded_sha256,
            "content_sha256": uploaded_sha256,
            "remote_file_sha256": None,
            "license": meta.get("license", "Unspecified"),
            "verification_status": status,
            "verification_timestamp": now_iso,
            "match_result": False,
            "provenance_confidence": confidence,
            "explanation": (
                f"Local dataset uploaded with declared origin: '{meta.get('declared_origin') or 'User Supplied'}'. "
                f"SHA-256 fingerprinted."
                if has_declared_origin else
                "Local dataset uploaded without external provenance reference. Origin marked UNKNOWN; content fingerprinted."
            ),
        }


# =====================================================================
# 4. UNIVERSAL CONNECTOR REGISTRY
# =====================================================================

class UniversalSourceRegistry:
    """Registry that dynamically resolves the appropriate connector."""

    def __init__(self):
        self.connectors = [
            GitHubConnector(),
            HuggingFaceConnector(),
            KaggleConnector(),
            GoogleDriveConnector(),
            DropboxConnector(),
            RestApiConnector(),
            DatabaseConnector(),
            WebsiteConnector(),
            LocalUploadConnector(),  # Default fallback
        ]

    def resolve_connector(self, url: Optional[str] = None, source_type: Optional[str] = None) -> BaseSourceConnector:
        # 1. Match by explicit source_type if specified
        if source_type:
            st = source_type.upper().strip()
            if st == SourceType.GITHUB:
                return self.connectors[0]
            elif st == SourceType.HUGGINGFACE:
                return self.connectors[1]
            elif st == SourceType.KAGGLE:
                return self.connectors[2]
            elif st == SourceType.GOOGLE_DRIVE:
                return self.connectors[3]
            elif st == SourceType.DROPBOX:
                return self.connectors[4]
            elif st == SourceType.REST_API:
                return self.connectors[5]
            elif st == SourceType.DATABASE:
                return self.connectors[6]
            elif st == SourceType.WEBSITE:
                return self.connectors[7]
            elif st in (SourceType.LOCAL_UPLOAD, SourceType.UNKNOWN):
                return self.connectors[8]

        # 2. Match by URL pattern
        if url:
            for connector in self.connectors:
                if connector.identify(url):
                    return connector

        # 3. Fallback to LocalUploadConnector
        return self.connectors[-1]


REGISTRY = UniversalSourceRegistry()


def verify_universal_dataset_source(
    uploaded_bytes: bytes,
    uploaded_filename: str,
    source_type: Optional[str] = None,
    source_url: Optional[str] = None,
    dataset_name: Optional[str] = None,
    dataset_version: Optional[str] = None,
    declared_origin: Optional[str] = None,
    source_metadata: Optional[Dict[str, Any]] = None,
    remote_bytes_override: Optional[bytes] = None,
) -> Dict[str, Any]:
    """
    Main entry point for Universal Data Source Traceability and Verification.
    Routes to the appropriate connector and outputs a standardized verification record.
    """
    meta = dict(source_metadata or {})
    if dataset_name:
        meta["dataset_name"] = dataset_name
    if dataset_version:
        meta["dataset_version"] = dataset_version
    if declared_origin:
        meta["declared_origin"] = declared_origin
    if source_type:
        meta["source_type"] = source_type

    connector = REGISTRY.resolve_connector(source_url, source_type)
    return connector.verify(
        uploaded_bytes=uploaded_bytes,
        uploaded_filename=uploaded_filename,
        url=source_url,
        metadata=meta,
        remote_bytes_override=remote_bytes_override,
    )


def parse_github_url(url: str) -> Dict[str, Any]:
    """Parse GitHub repository and file references, maintaining backward compatibility."""
    cleaned = (url or "").strip()
    u = cleaned.lower()
    is_github = "github.com" in u or "raw.githubusercontent.com" in u
    unsupported = any(ext in u for ext in ["kaggle.com", "huggingface.co", "drive.google.com", "dropbox.com"])

    owner = None
    repo = None
    branch = "main"
    file_path = None
    raw_url = None

    if is_github:
        raw_match = re.match(
            r"^https?://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$",
            cleaned, re.IGNORECASE
        )
        if raw_match:
            owner, repo, branch, file_path = raw_match.groups()
            raw_url = cleaned

        blob_match = re.match(
            r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$",
            cleaned, re.IGNORECASE
        )
        if blob_match:
            owner, repo, branch, file_path = blob_match.groups()
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{file_path}"

        repo_match = re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", cleaned, re.IGNORECASE)
        if repo_match and not file_path:
            owner, repo = repo_match.groups()

    return {
        "is_github": is_github,
        "is_unsupported_external": unsupported or (not is_github and bool(cleaned)),
        "owner": owner,
        "repo": repo,
        "branch_or_commit": branch,
        "file_path": file_path,
        "raw_url": raw_url,
        "repo_url": f"https://github.com/{owner}/{repo}" if (owner and repo) else cleaned,
    }


# Backward compatibility alias for existing router & tests
def verify_github_dataset_source(
    uploaded_bytes: bytes,
    uploaded_filename: str,
    github_file_url: Optional[str] = None,
    github_repo_url: Optional[str] = None,
    file_path_in_repo: Optional[str] = None,
    branch_or_commit: Optional[str] = None,
    dataset_version: Optional[str] = None,
    remote_bytes_override: Optional[bytes] = None,
) -> Dict[str, Any]:
    url = github_file_url or github_repo_url
    if not url:
        return {
            "source_id": "src_local_declared",
            "source_type": "LOCAL_UPLOAD",
            "source_platform": "Local Upload",
            "verification_status": "SOURCE INFORMATION MISSING",
            "match_result": False,
            "uploaded_filename": uploaded_filename,
            "uploaded_file_sha256": calculate_sha256(uploaded_bytes),
            "remote_file_sha256": None,
            "explanation": "No GitHub URL or exact file path provided upon upload.",
        }

    parsed = parse_github_url(url)
    if parsed.get("repo") and not parsed.get("file_path") and not file_path_in_repo:
        return {
            "source_id": "src_local_declared",
            "source_type": "LOCAL_UPLOAD",
            "source_platform": "Local Upload",
            "verification_status": "SOURCE INFORMATION MISSING",
            "match_result": False,
            "uploaded_filename": uploaded_filename,
            "uploaded_file_sha256": calculate_sha256(uploaded_bytes),
            "remote_file_sha256": None,
            "explanation": "No GitHub URL or exact file path provided upon upload.",
        }

    if parsed["is_unsupported_external"]:
        return {
            "source_id": "src_external_declared",
            "source_type": "UNKNOWN",
            "source_platform": "External",
            "verification_status": "SOURCE NOT VERIFIED",
            "match_result": False,
            "uploaded_filename": uploaded_filename,
            "uploaded_file_sha256": calculate_sha256(uploaded_bytes),
            "remote_file_sha256": None,
            "explanation": f"Unsupported external source platform: '{url}'. Use universal source verification.",
        }

    meta = {
        "source_type": SourceType.GITHUB,
        "file_path_in_repo": file_path_in_repo,
        "branch_or_commit": branch_or_commit,
        "dataset_version": dataset_version,
    }
    res = verify_universal_dataset_source(
        uploaded_bytes=uploaded_bytes,
        uploaded_filename=uploaded_filename,
        source_type=SourceType.GITHUB,
        source_url=url,
        dataset_version=dataset_version,
        source_metadata=meta,
        remote_bytes_override=remote_bytes_override,
    )
    v_stat = res.get("verification_status")
    if v_stat == VerificationStatus.CONTENT_MATCHED:
        res["verification_status"] = "SOURCE MATCHED"
    elif v_stat == VerificationStatus.SOURCE_NOT_ACCESSIBLE:
        res["verification_status"] = "SOURCE NOT VERIFIED"
    elif v_stat == VerificationStatus.SOURCE_UNKNOWN:
        res["verification_status"] = "SOURCE INFORMATION MISSING"

    return res


def compare_dataset_fingerprints(record_a: Dict[str, Any], record_b: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare two dataset fingerprints between two local uploads.
    Kept strictly separate from remote source verification.
    """
    hash_a = record_a.get("content_sha256") or record_a.get("uploaded_file_sha256") or record_a.get("snapshot_sha256") or ""
    hash_b = record_b.get("content_sha256") or record_b.get("uploaded_file_sha256") or record_b.get("snapshot_sha256") or ""

    name_a = record_a.get("original_filename") or record_a.get("uploaded_filename") or record_a.get("dataset_name") or "Upload A"
    name_b = record_b.get("original_filename") or record_b.get("uploaded_filename") or record_b.get("dataset_name") or "Upload B"

    ver_a = record_a.get("dataset_version") or "v1.0"
    ver_b = record_b.get("dataset_version") or "v1.0"

    if not hash_a or not hash_b:
        return {
            "match": False,
            "status": "NOT_COMPARABLE",
            "explanation": "One or both datasets are missing cryptographic SHA-256 fingerprints.",
            "hash_a": hash_a,
            "hash_b": hash_b,
        }

    is_match = (hash_a.lower() == hash_b.lower())

    if is_match:
        status = "IDENTICAL"
        explanation = f"Cryptographic match verified. '{name_a}' and '{name_b}' share the identical SHA-256 fingerprint ({hash_a[:16]}...)."
    else:
        if name_a == name_b or ver_a != ver_b:
            status = "MODIFIED"
            explanation = (
                f"Dataset content has changed between versions ({ver_a} -> {ver_b}). "
                f"SHA-256 digests differ: {hash_a[:12]}... vs {hash_b[:12]}... Byte content or records were modified."
            )
        else:
            status = "DIFFERENT_FILES"
            explanation = (
                f"Distinct datasets with non-matching cryptographic digests. "
                f"'{name_a}' ({hash_a[:12]}...) != '{name_b}' ({hash_b[:12]}...)."
            )

    return {
        "match": is_match,
        "status": status,
        "explanation": explanation,
        "upload_a": {
            "name": name_a,
            "version": ver_a,
            "sha256": hash_a,
            "verification_status": record_a.get("verification_status"),
            "source_platform": record_a.get("source_platform", "Unknown"),
        },
        "upload_b": {
            "name": name_b,
            "version": ver_b,
            "sha256": hash_b,
            "verification_status": record_b.get("verification_status"),
            "source_platform": record_b.get("source_platform", "Unknown"),
        },
        "comparison_timestamp": datetime.now(timezone.utc).isoformat(),
    }


# =====================================================================
# 5. DERIVED DATASET & TRANSFORMATION LINEAGE
# =====================================================================

def create_derived_dataset(
    parent_dataset_ids: List[str],
    derived_bytes: bytes,
    derived_filename: str,
    transformation_notes: str,
    supplied_by_user: str = "local_user",
) -> Dict[str, Any]:
    """
    Record a derived dataset transformed or combined from one or more parent datasets.
    Lineage: (:DerivedDataset)-[:TRANSFORMED_FROM]->(:Dataset)
    """
    derived_sha256 = calculate_sha256(derived_bytes)
    now_iso = datetime.now(timezone.utc).isoformat()
    derived_id = f"ds_derived_{derived_sha256[:10]}"

    return {
        "dataset_id": derived_id,
        "source_id": f"src_derived_{derived_sha256[:10]}",
        "source_type": "DERIVED",
        "source_platform": "ProofMesh Transformation Pipeline",
        "original_filename": derived_filename,
        "dataset_name": f"Derived: {derived_filename}",
        "dataset_version": "v_derived_1.0",
        "retrieval_timestamp": now_iso,
        "retrieval_method": "TRANSFORMATION_DERIVATION",
        "supplied_by_user": supplied_by_user,
        "content_sha256": derived_sha256,
        "uploaded_file_sha256": derived_sha256,
        "derived_from": parent_dataset_ids,
        "transformation_notes": transformation_notes,
        "verification_status": VerificationStatus.SOURCE_VERIFIED,
        "provenance_confidence": 95,
        "explanation": f"Derived dataset created from {len(parent_dataset_ids)} parent dataset(s). Transformation: {transformation_notes}",
    }


# =====================================================================
# 6. UNIVERSAL NEO4J GRAPH REGISTRATION
# =====================================================================

def register_dataset_source_in_neo4j(
    verification_record: Dict[str, Any],
    upload_id: str,
    agent_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
    neo4j_loader_instance=None,
    user_id: Optional[int] = None,
) -> Tuple[bool, str]:
    """
    Register Universal (:DataSource), (:Dataset), or (:DerivedDataset) nodes in Neo4j
    and connect complete provenance lineage:
      (:DataSource) -[:ORIGINATED_FROM / :PROVIDED_BY]-> (:Dataset)
      (:Agent) -[:USED_DATASET]-> (:Dataset)
      (:Workflow) -[:USED_DATASET]-> (:Dataset)
      If derived: (:DerivedDataset) -[:TRANSFORMED_FROM / :COMBINED_FROM]-> (:Dataset)
    """
    source_id = verification_record.get("source_id") or f"src_{upload_id}"
    dataset_id = verification_record.get("dataset_id") or f"ds_{upload_id}"
    sha256_hash = verification_record.get("content_sha256") or verification_record.get("uploaded_file_sha256") or ""
    remote_sha256 = verification_record.get("remote_file_sha256") or ""
    source_url = verification_record.get("source_url") or verification_record.get("github_file_url") or ""
    platform = verification_record.get("source_platform") or "Local Upload"
    source_type = verification_record.get("source_type") or "UNKNOWN"
    name = (
        verification_record.get("dataset_name")
        or verification_record.get("original_filename")
        or verification_record.get("uploaded_filename")
        or f"Dataset-{upload_id}"
    )
    status = verification_record.get("verification_status", VerificationStatus.SOURCE_UNKNOWN)
    license_str = verification_record.get("license", "Not Specified")
    version = verification_record.get("dataset_version", "v1.0")
    retrieval_method = verification_record.get("retrieval_method", "UPLOAD")
    owner_user_id = user_id if user_id is not None else verification_record.get("user_id")
    now_iso = datetime.now(timezone.utc).isoformat()

    loader = neo4j_loader_instance
    created_loader = loader is None

    try:
        if loader is None:
            from neo4j_loader import Neo4jProvenanceLoader
            loader = Neo4jProvenanceLoader()

        query = """
        MERGE (s:DataSource {source_id: $source_id})
        SET s.name = $name,
            s.platform = $platform,
            s.source_type = $source_type,
            s.source_url = $source_url,
            s.license = $license,
            s.registered_at = $registered_at,
            s.user_id = COALESCE($user_id, s.user_id)

        MERGE (d:Dataset {dataset_id: $dataset_id})
        SET d.name = $name,
            d.content_sha256 = $sha256,
            d.remote_sha256 = $remote_sha256,
            d.verification_status = $status,
            d.version = $version,
            d.retrieval_method = $retrieval_method,
            d.verified_at = $registered_at,
            d.user_id = COALESCE($user_id, d.user_id)

        MERGE (d)-[:PROVIDED_BY]->(s)
        MERGE (d)-[:ORIGINATED_FROM]->(s)
        RETURN d, s
        """

        with loader.get_session() as session:
            session.run(
                query,
                source_id=source_id,
                dataset_id=dataset_id,
                name=name,
                platform=platform,
                source_type=source_type,
                source_url=source_url,
                sha256=sha256_hash,
                remote_sha256=remote_sha256,
                status=status,
                license=license_str,
                version=version,
                retrieval_method=retrieval_method,
                registered_at=now_iso,
                user_id=owner_user_id,
            )

            # Link to Agent if provided
            target_agent = agent_id or f"agent_{upload_id}"
            session.run(
                """
                MATCH (d:Dataset {dataset_id: $dataset_id})
                MATCH (a:Agent {agent_id: $agent_id})
                MERGE (a)-[:USED_DATASET]->(d)
                """,
                dataset_id=dataset_id, agent_id=target_agent
            )

            # Link to Workflow if provided
            if workflow_id:
                session.run(
                    """
                    MATCH (d:Dataset {dataset_id: $dataset_id})
                    MATCH (w:Workflow {workflow_id: $workflow_id})
                    MERGE (w)-[:USED_DATASET]->(d)
                    """,
                    dataset_id=dataset_id, workflow_id=workflow_id
                )

            # Link derived datasets if parents exist
            derived_from = verification_record.get("derived_from") or []
            rel_type = "COMBINED_FROM" if len(derived_from) > 1 else "TRANSFORMED_FROM"
            for parent_id in derived_from:
                session.run(
                    f"""
                    MATCH (child:Dataset {{dataset_id: $child_id}})
                    MATCH (parent:Dataset {{dataset_id: $parent_id}})
                    MERGE (child)-[:{rel_type}]->(parent)
                    """,
                    child_id=dataset_id, parent_id=parent_id
                )

        verification_record["neo4j_registered"] = True
        verification_record["neo4j_source_id"] = source_id
        verification_record["neo4j_dataset_id"] = dataset_id
        return True, f"Successfully registered Universal Dataset '{name}' ({dataset_id}) into Neo4j graph."

    except Exception as exc:
        verification_record["neo4j_registered"] = False
        verification_record["neo4j_error"] = str(exc)
        return False, f"Neo4j registration skipped or unavailable: {str(exc)}"
    finally:
        if created_loader and loader is not None:
            try:
                loader.close()
            except Exception:
                pass
