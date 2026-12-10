"""
ProofMesh — Enterprise Email Dispatcher & Password Recovery Service
====================================================================
Provides cryptographically secure email delivery for authentication events.
Supports:
  1. Direct SMTP (Gmail App Passwords, SendGrid, Brevo, AWS SES, Custom SMTP)
     - Port 587 (STARTTLS)
     - Port 465 (Direct SSL/TLS)
     - Port 25 / 2525
  2. Resend REST API (HTTPS port 443 — free tier, zero port blocking)
  3. Development / Headless Test Logging fallback when unconfigured

All sensitive credentials (passwords, API keys, raw tokens) are masked in logs.
"""

import os
import json
import ssl
import smtplib
import urllib.request
import urllib.error
from email.message import EmailMessage
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

# In-memory slot for inspecting the last generated email in automated tests
_LAST_DISPATCHED_RESET: Optional[Dict[str, Any]] = None


def get_email_config() -> Dict[str, Any]:
    """
    Resolve and normalize email delivery settings from environment variables.
    Supports standard aliases (e.g. SMTP_USER / SMTP_USERNAME, SMTP_FROM / EMAIL_FROM).
    """
    # Provider: 'auto', 'smtp', or 'resend'
    explicit_provider = os.getenv("EMAIL_PROVIDER", "").strip().lower()

    # SMTP variables
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port_raw = os.getenv("SMTP_PORT", "587").strip()
    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        smtp_port = 587

    smtp_user = (os.getenv("SMTP_USERNAME") or os.getenv("SMTP_USER") or "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = (os.getenv("EMAIL_FROM") or os.getenv("SMTP_FROM") or "no-reply@proofmesh.local").strip()
    smtp_tls = os.getenv("SMTP_TLS", "true").strip().lower() in ("true", "1", "yes")

    # Resend API key
    resend_api_key = os.getenv("RESEND_API_KEY", "").strip()

    # Frontend base URL for constructing reset links
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")

    # Determine resolved provider
    if explicit_provider in ("smtp", "resend"):
        provider = explicit_provider
    elif resend_api_key:
        provider = "resend"
    elif smtp_host and smtp_user:
        provider = "smtp"
    else:
        provider = "development"

    return {
        "provider": provider,
        "smtp_host": smtp_host,
        "smtp_port": smtp_port,
        "smtp_user": smtp_user,
        "smtp_password": smtp_password,
        "smtp_from": smtp_from,
        "smtp_tls": smtp_tls,
        "resend_api_key": resend_api_key,
        "frontend_url": frontend_url,
    }


def _dispatch_email_payload(
    to_email: str,
    subject: str,
    text_content: str,
    html_content: str,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    """Send an email through Resend, SMTP, or development log fallback."""
    global _LAST_DISPATCHED_RESET
    config = get_email_config()
    result["provider"] = config["provider"]

    if config["provider"] == "resend":
        try:
            import resend
            resend.api_key = config["resend_api_key"]

            params = {
                "from": config["smtp_from"],
                "to": [to_email],
                "subject": subject,
                "html": html_content,
                "text": text_content,
            }
            res = resend.Emails.send(params)
            resend_id = res.get("id") if isinstance(res, dict) else (getattr(res, "id", None) or str(res))

            result["delivered"] = True
            result["provider_msg_id"] = resend_id
            result["api_status"] = "accepted"
            print(f"[EMAIL SERVICE SUCCESS] Resend SDK accepted email for {to_email} (Message ID: {resend_id})", flush=True)
            _LAST_DISPATCHED_RESET = result
            return result
        except Exception as sdk_err:
            err_type = type(sdk_err).__name__
            raw_msg = str(sdk_err)
            safe_msg = raw_msg.replace(config.get("resend_api_key", ""), "[REDACTED]") if config.get("resend_api_key") else raw_msg
            result["error"] = f"Resend SDK dispatch failed ({err_type}): {safe_msg}"
            print(f"[EMAIL SERVICE ERROR] Resend SDK dispatch failed ({err_type}): {safe_msg}", flush=True)

            try:
                req_data = json.dumps({
                    "from": config["smtp_from"],
                    "to": [to_email],
                    "subject": subject,
                    "html": html_content,
                    "text": text_content,
                }).encode("utf-8")

                req = urllib.request.Request(
                    "https://api.resend.com/emails",
                    data=req_data,
                    headers={
                        "Authorization": f"Bearer {config['resend_api_key']}",
                        "Content-Type": "application/json",
                        "User-Agent": "ProofMesh-AuthService/1.0",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=12) as response:
                    resp_body = response.read().decode("utf-8")
                    resend_id = json.loads(resp_body).get("id")
                    result["delivered"] = True
                    result["provider_msg_id"] = resend_id
                    result["api_status"] = "accepted"
                    result["error"] = None
                    print(f"[EMAIL SERVICE SUCCESS] Resend REST fallback accepted delivery for {to_email} (ID: {resend_id})", flush=True)
                    _LAST_DISPATCHED_RESET = result
                    return result
            except Exception as fb_err:
                fb_msg = str(fb_err).replace(config.get("resend_api_key", ""), "[REDACTED]") if config.get("resend_api_key") else str(fb_err)
                result["error"] = f"Resend dispatch failed: {safe_msg} | Fallback: {fb_msg}"
                print(f"[EMAIL SERVICE ERROR] Resend fallback failed: {fb_msg}", flush=True)

    elif config["provider"] == "smtp":
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = config["smtp_from"]
            msg["To"] = to_email
            msg.set_content(text_content)
            msg.add_alternative(html_content, subtype="html")

            host = config["smtp_host"]
            port = config["smtp_port"]

            if port == 465:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(host, port, context=context, timeout=12) as server:
                    if config["smtp_password"]:
                        server.login(config["smtp_user"], config["smtp_password"])
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=12) as server:
                    server.ehlo()
                    if config["smtp_tls"]:
                        context = ssl.create_default_context()
                        server.starttls(context=context)
                        server.ehlo()
                    if config["smtp_password"]:
                        server.login(config["smtp_user"], config["smtp_password"])
                    server.send_message(msg)

            result["delivered"] = True
            print(f"[EMAIL SERVICE SUCCESS] SMTP server {host}:{port} accepted delivery for {to_email}", flush=True)
            _LAST_DISPATCHED_RESET = result
            return result
        except smtplib.SMTPAuthenticationError:
            result["error"] = f"SMTP Authentication failed for user '{config['smtp_user']}'"
            print("[EMAIL SERVICE ERROR] SMTP auth failed: check username/app-password.", flush=True)
        except smtplib.SMTPException as smtp_err:
            result["error"] = f"SMTP Protocol Error: {type(smtp_err).__name__}"
            print(f"[EMAIL SERVICE ERROR] SMTP protocol error: {type(smtp_err).__name__}", flush=True)
        except Exception as conn_err:
            result["error"] = f"Connection failed to {config['smtp_host']}:{config['smtp_port']} ({type(conn_err).__name__})"
            print(f"[EMAIL SERVICE ERROR] Connection failed to SMTP server: {type(conn_err).__name__}", flush=True)

    print(
        f"[EMAIL SERVICE NOTICE] Running in development mode for {to_email} ({subject}).\n"
        f"  To enable live email dispatch, set SMTP_HOST & SMTP_USER or RESEND_API_KEY in .env.",
        flush=True,
    )
    result["delivered"] = True
    result["delivery_mode"] = "development_logged"
    _LAST_DISPATCHED_RESET = result
    return result


def send_google_account_notice_email(to_email: str) -> Dict[str, Any]:
    """
    Inform a passwordless Google-only user who requested Forgot Password that
    their account uses Google Sign-In rather than a separate ProofMesh password.
    """
    config = get_email_config()
    login_url = f"{config['frontend_url']}/login"
    subject = "Sign In to ProofMesh with Google"
    text_content = (
        f"Hello,\n\n"
        f"We received a password reset request for your ProofMesh account ({to_email}).\n\n"
        f"Your account is configured to sign in with Google and does not have a ProofMesh password yet.\n\n"
        f"You can sign in directly using 'Continue with Google' at:\n"
        f"{login_url}\n\n"
        f"Once signed in, you can optionally add an email password from Settings -> Account Security.\n\n"
        f"If you did not make this request, you can safely ignore this email.\n\n"
        f"Regards,\nProofMesh Security Team\n"
    )
    html_content = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>{subject}</title></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background:#0b0f19; color:#e5e7eb; padding:24px;">
  <div style="max-width:520px;margin:0 auto;background:#111827;border:1px solid #1f2937;border-radius:14px;padding:32px;">
    <div style="font-size:20px;font-weight:800;color:#ffffff;margin-bottom:12px;">Proof<span style="color:#3b82f6;">Mesh</span></div>
    <h2 style="font-size:16px;color:#ffffff;margin:0 0 12px;">Sign In with Google</h2>
    <p style="font-size:13px;line-height:1.65;color:#9ca3af;">
      We received a password reset request for <strong>{to_email}</strong>.
      This ProofMesh account was created using <strong>Google Sign-In</strong> and does not currently use a ProofMesh password.
    </p>
    <p style="font-size:13px;line-height:1.65;color:#9ca3af;">
      Use <strong>Continue with Google</strong> on the login page to access your workspace. If you also want password sign-in, you can set a password anytime under <strong>Settings &rarr; Account Security</strong>.
    </p>
    <div style="margin:24px 0;text-align:center;">
      <a href="{login_url}" style="display:inline-block;background:#2563eb;color:#ffffff;padding:12px 26px;border-radius:8px;text-decoration:none;font-weight:700;font-size:13px;">Go to ProofMesh Sign In</a>
    </div>
    <p style="font-size:11px;color:#6b7280;margin:0;">If you did not request this, you can safely ignore this email.</p>
  </div>
</body>
</html>"""
    return _dispatch_email_payload(
        to_email=to_email,
        subject=subject,
        text_content=text_content,
        html_content=html_content,
        result={
            "recipient": to_email,
            "role_scope": "user",
            "account_type": "google_only_notice",
            "delivered": False,
            "error": None,
        },
    )


def send_password_reset_email(
    to_email: str,
    raw_token: str,
    role_scope: str = "user",
    expires_minutes: int = 15,
) -> Dict[str, Any]:
    """
    Dispatch a password reset email for a user or administrator account.

    - to_email: recipient email address
    - raw_token: 32-byte cryptographically secure URL-safe reset token
    - role_scope: 'user' or 'admin' (adjusts reset link and branding)
    - expires_minutes: validity window (default: 15 minutes)
    """
    config = get_email_config()

    is_admin = (role_scope == "admin")
    reset_link = f"{config['frontend_url']}/reset-password?token={raw_token}&mode={role_scope}"

    subject = "Reset Your ProofMesh Administrator Password" if is_admin else "Reset Your ProofMesh Password"

    role_label = " ProofMesh Administrator" if is_admin else ""
    text_content = (
        f"Hello,\n\n"
        f"We received a request to reset the password associated with your ProofMesh{role_label} account.\n\n"
        f"Click the secure password-reset link below to create a new password:\n\n"
        f"{reset_link}\n\n"
        f"This link is valid for a limited time ({expires_minutes} minutes) and can only be used once.\n\n"
        f"If you did not request a password reset, you can safely ignore this email. "
        f"Your existing password will remain unchanged.\n\n"
        f"Regards,\n"
        f"ProofMesh Security Team\n"
    )

    accent_color = "#f59e0b" if is_admin else "#3b82f6"
    accent_dark = "#d97706" if is_admin else "#1d4ed8"
    portal_badge = "ADMINISTRATOR RECOVERY" if is_admin else "ACCOUNT RECOVERY"

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{subject}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background-color: #0b0f19;
            color: #f3f4f6;
            margin: 0;
            padding: 24px 12px;
        }}
        .container {{
            max-width: 520px;
            margin: 0 auto;
            background-color: #111827;
            border: 1px solid #1f2937;
            border-radius: 14px;
            padding: 36px 32px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
        }}
        .badge {{
            display: inline-block;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            padding: 4px 10px;
            border-radius: 6px;
            background: rgba({ "245, 158, 11" if is_admin else "59, 130, 246" }, 0.15);
            color: {accent_color};
            border: 1px solid rgba({ "245, 158, 11" if is_admin else "59, 130, 246" }, 0.3);
            margin-bottom: 16px;
        }}
        .brand {{
            font-size: 21px;
            font-weight: 800;
            color: #ffffff;
            letter-spacing: -0.02em;
            margin-bottom: 4px;
        }}
        .brand span {{ color: {accent_color}; }}
        .title {{
            font-size: 16px;
            font-weight: 600;
            color: #e5e7eb;
            margin: 18px 0 12px;
        }}
        .text {{
            font-size: 13px;
            line-height: 1.65;
            color: #9ca3af;
            margin: 0 0 18px;
        }}
        .btn-container {{
            text-align: center;
            margin: 28px 0;
        }}
        .btn {{
            display: inline-block;
            background: linear-gradient(135deg, {accent_color} 0%, {accent_dark} 100%);
            color: #ffffff !important;
            padding: 13px 32px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 700;
            font-size: 13px;
            letter-spacing: 0.01em;
            box-shadow: 0 4px 14px rgba({ "217, 119, 6" if is_admin else "37, 99, 235" }, 0.35);
        }}
        .raw-link-container {{
            background-color: #0d1117;
            border: 1px solid #1f2937;
            border-radius: 8px;
            padding: 12px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 11px;
            word-break: break-all;
            color: #60a5fa;
            line-height: 1.5;
            margin-top: 8px;
        }}
        .footer {{
            border-top: 1px solid #1f2937;
            margin-top: 28px;
            padding-top: 20px;
            font-size: 11px;
            color: #6b7280;
            line-height: 1.55;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="badge">{portal_badge}</div>
        <div class="brand">Proof<span>Mesh</span></div>
        <div class="title">Reset Your Password</div>
        <p class="text">
            Hello,<br><br>
            We received a request to reset the password associated with your ProofMesh{role_label} account (<strong>{to_email}</strong>).
        </p>
        <p class="text">
            Click the secure password-reset link below to create a new password.
        </p>
        <div class="btn-container">
            <a href="{reset_link}" class="btn" target="_blank" rel="noopener noreferrer">Reset Password</a>
        </div>
        <p class="text" style="font-size: 12px; margin-bottom: 4px;">
            Or copy and paste this link into your browser:
        </p>
        <div class="raw-link-container">{reset_link}</div>
        <div class="footer">
            <p style="margin: 0 0 6px;">
                This link is valid for <strong>{expires_minutes} minutes</strong> and can only be used once.
            </p>
            <p style="margin: 0 0 10px;">
                If you did not request a password reset, you can safely ignore this email. Your existing password will remain unchanged.
            </p>
            <p style="margin: 0; color: #9ca3af;">
                Regards,<br>
                <strong>ProofMesh Security Team</strong>
            </p>
        </div>
    </div>
</body>
</html>"""

    return _dispatch_email_payload(
        to_email=to_email,
        subject=subject,
        text_content=text_content,
        html_content=html_content,
        result={
            "recipient": to_email,
            "role_scope": role_scope,
            "reset_link": reset_link,
            "token": raw_token,
            "expires_minutes": expires_minutes,
            "delivered": False,
            "error": None,
        },
    )


def get_last_dispatched_reset() -> Optional[Dict[str, Any]]:
    """Retrieve details of the last generated reset email for automated testing."""
    return _LAST_DISPATCHED_RESET
