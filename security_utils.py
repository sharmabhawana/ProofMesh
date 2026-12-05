"""
ProofMesh — Security & Validation Utilities

Provides:
- Strict URL validation & SSRF prevention (blocks loopback, private, link-local,
  cloud metadata IPs such as 169.254.169.254 and metadata.google.internal)
- Redirect-safe HTTP/HTTPS streaming fetcher with strict timeouts and size limits
- Safe ZIP archive extraction with path-traversal and zip-bomb protections
"""

import io
import ipaddress
import socket
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests

MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25 MB upload/download limit
MAX_UNCOMPRESSED_ZIP_BYTES = 100 * 1024 * 1024  # 100 MB zip-bomb cap
MAX_ZIP_FILES = 100
DEFAULT_REQUEST_TIMEOUT = 15.0

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "100.100.100.200",
    "fd00:ec2::254",
}


class SecurityValidationError(ValueError):
    """Raised when a URL, redirect, or archive fails security validation."""


def _is_blocked_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    """Return True if an IP address belongs to a private, loopback, link-local, or non-public range."""
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or str(ip_obj) == "169.254.169.254"
    )


def validate_public_url(url: str) -> str:
    """
    Validate URL scheme, hostname, and resolved IP addresses to prevent SSRF attacks.
    Returns the normalized URL string or raises SecurityValidationError.
    """
    if not url or not isinstance(url, str):
        raise SecurityValidationError("A valid URL string is required.")

    cleaned = url.strip()
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() not in ("http", "https"):
        raise SecurityValidationError(
            f"Unsupported URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are allowed."
        )

    if not parsed.netloc or not parsed.hostname:
        raise SecurityValidationError("URL must include a valid hostname.")

    if parsed.username or parsed.password:
        raise SecurityValidationError("URLs containing embedded userinfo credentials are not permitted.")

    hostname = parsed.hostname.strip().lower().rstrip(".")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise SecurityValidationError(
            f"Access to internal or metadata hostname '{hostname}' is blocked for SSRF protection."
        )

    # Check if hostname is directly an IP literal
    try:
        ip_literal = ipaddress.ip_address(hostname)
        if _is_blocked_ip(ip_literal):
            raise SecurityValidationError(
                f"Access to non-public IP address '{hostname}' is blocked for SSRF protection."
            )
        return cleaned
    except ValueError:
        pass  # Hostname is a domain name; resolve via DNS

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SecurityValidationError(f"Unable to resolve hostname '{hostname}': {exc}") from exc

    if not addr_info:
        raise SecurityValidationError(f"No DNS records resolved for hostname '{hostname}'.")

    for entry in addr_info:
        sockaddr = entry[4]
        if not sockaddr:
            continue
        resolved_ip_str = sockaddr[0].split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(resolved_ip_str)
        except ValueError as exc:
            raise SecurityValidationError(f"Invalid resolved IP '{resolved_ip_str}'.") from exc
        if _is_blocked_ip(ip_obj):
            raise SecurityValidationError(
                f"Hostname '{hostname}' resolved to blocked non-public IP '{resolved_ip_str}'."
            )

    return cleaned


def safe_fetch_url(
    url: str,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
    timeout: float = DEFAULT_REQUEST_TIMEOUT,
    max_redirects: int = 5,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[bytes, str, str, Dict[str, str]]:
    """
    Safely retrieve remote content with SSRF checks on initial URL and every redirect hop,
    strict request timeouts, and streaming byte caps.

    Returns (content_bytes, final_url, content_type, response_headers).
    """
    current_url = validate_public_url(url)
    req_headers = {
        "User-Agent": "ProofMesh-Provenance-Verifier/2.0",
        "Accept": "*/*",
    }
    if headers:
        req_headers.update(headers)

    session = requests.Session()
    try:
        for _ in range(max_redirects + 1):
            validate_public_url(current_url)
            resp = session.get(
                current_url,
                headers=req_headers,
                timeout=timeout,
                allow_redirects=False,
                stream=True,
            )

            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location")
                resp.close()
                if not location:
                    raise SecurityValidationError("HTTP redirect response missing Location header.")
                next_url = urljoin(current_url, location)
                current_url = validate_public_url(next_url)
                continue

            if resp.status_code != 200:
                status_code = resp.status_code
                reason = resp.reason
                resp.close()
                raise RuntimeError(f"Remote server returned HTTP {status_code} ({reason}).")

            content_length = resp.headers.get("Content-Length")
            if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                resp.close()
                raise ValueError(
                    f"Remote resource exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
                )

            chunks: List[bytes] = []
            total_read = 0
            try:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total_read += len(chunk)
                    if total_read > max_bytes:
                        raise ValueError(
                            f"Remote download exceeded maximum allowed size of {max_bytes // (1024 * 1024)} MB."
                        )
                    chunks.append(chunk)
            finally:
                resp.close()

            content_type = resp.headers.get("Content-Type", "application/octet-stream")
            return b"".join(chunks), current_url, content_type, dict(resp.headers)

        raise SecurityValidationError(f"Exceeded maximum redirect hops ({max_redirects}).")
    finally:
        session.close()


def safe_extract_zip_entries(
    zip_bytes: bytes,
    allowed_extensions: Optional[set] = None,
    max_uncompressed_bytes: int = MAX_UNCOMPRESSED_ZIP_BYTES,
    max_files: int = MAX_ZIP_FILES,
) -> Dict[str, bytes]:
    """
    Safely inspect and extract entries from a ZIP buffer in memory.
    Blocks directory traversal ('..', absolute paths, drive letters) and zip bombs.
    """
    if allowed_extensions is None:
        allowed_extensions = {".csv", ".json", ".jsonl", ".txt"}

    extracted: Dict[str, bytes] = {}
    total_uncompressed = 0

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise SecurityValidationError(
                f"ZIP archive contains {len(infos)} entries, exceeding safe cap of {max_files}."
            )

        for info in infos:
            if info.is_dir():
                continue

            raw_name = info.filename.replace("\\", "/")
            if (
                raw_name.startswith("/")
                or ".." in raw_name.split("/")
                or (len(raw_name) >= 2 and raw_name[1] == ":")
            ):
                raise SecurityValidationError(f"Unsafe ZIP entry path rejected: '{info.filename}'.")

            ext = Path(raw_name).suffix.lower()
            if ext not in allowed_extensions:
                continue

            if info.file_size > max_uncompressed_bytes:
                raise SecurityValidationError(
                    f"ZIP entry '{raw_name}' declared size exceeds uncompressed safety limit."
                )

            with zf.open(info, "r") as member:
                data = member.read(max_uncompressed_bytes + 1)

            total_uncompressed += len(data)
            if total_uncompressed > max_uncompressed_bytes:
                raise SecurityValidationError(
                    "ZIP archive total uncompressed size exceeds safety limit (zip-bomb protection)."
                )

            extracted[raw_name] = data

    return extracted
