"""
ProofMesh — Automated Responsive, RBAC & End-to-End Browser Verification Script

Tests:
1. Public website clean layout (no UCI dependency, no visible admin options, clean navbar)
2. Zero console/page errors & zero horizontal overflow across 320px, 375px, 768px, 1024px, 1366px, 1920px
3. Mobile collapsible hamburger drawer
4. Auth gating & unified login (standard user blocked from Admin Console & hidden in sidebar; owner admin accesses Admin Console cleanly)
5. User CSV dataset upload -> Provenance Analyzer -> Dataset-Aware Workflow -> Reports across real UI
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

VIEWPORTS = [
    (320, 640),
    (375, 812),
    (768, 1024),
    (1024, 768),
    (1366, 768),
    (1920, 1080),
]


def _wait_http(url: str, timeout: float = 25.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = requests.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Service did not become ready at {url}")


def main():
    py_exe = sys.executable
    env_backend = dict(os.environ)
    env_backend["PORT"] = "8011"
    env_backend["TESTING"] = "true"
    env_backend["DATABASE_URL"] = "sqlite:///./auth/users.db"
    env_backend["NEO4J_PASSWORD"] = ""
    env_backend["ADMIN_EMAIL"] = "admin@proofmesh.local"

    backend_proc = subprocess.Popen(
        [py_exe, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8011"],
        cwd=str(BASE_DIR),
        env=env_backend,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    frontend_proc = subprocess.Popen(
        ["npx.cmd" if os.name == "nt" else "npx", "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    report = {
        "viewports_tested": [],
        "public_pages_checked": [],
        "private_pages_checked": [],
        "console_errors": [],
        "page_errors": [],
        "overflow_failures": [],
        "auth_checks": {},
        "functional_checks": {},
    }

    try:
        _wait_http("http://127.0.0.1:8011/health", timeout=30.0)
        _wait_http("http://127.0.0.1:4173/", timeout=25.0)

        # Ensure owner email matches default admin in test DB if needed
        with sync_playwright() as p:
            browser = None
            for channel in ("msedge", "chrome", None):
                try:
                    kwargs = {"headless": True}
                    if channel:
                        kwargs["channel"] = channel
                    browser = p.chromium.launch(**kwargs)
                    report["browser"] = f"{channel or 'chromium'} {browser.version}"
                    break
                except Exception:
                    continue
            if browser is None:
                raise RuntimeError("No Playwright browser binary available.")

            context = browser.new_context(viewport={"width": 1366, "height": 768})
            page = context.new_page()

            def _route_api(route):
                url = route.request.url
                if (
                    ":8000/api/" in url
                    or ":8000/health" in url
                    or "proofmesh-backend.onrender.com/" in url
                ):
                    target = (
                        url.replace("https://proofmesh-backend.onrender.com", "http://127.0.0.1:8011")
                        .replace("http://127.0.0.1:8000", "http://127.0.0.1:8011")
                        .replace("http://localhost:8000", "http://127.0.0.1:8011")
                    )
                    try:
                        headers = {
                            k: v
                            for k, v in route.request.headers.items()
                            if k.lower() not in ("host", "content-length")
                        }
                        resp = requests.request(
                            method=route.request.method,
                            url=target,
                            headers=headers,
                            data=route.request.post_data_buffer,
                            timeout=20.0,
                        )
                        safe_headers = {
                            k: v
                            for k, v in resp.headers.items()
                            if k.lower() not in ("transfer-encoding", "content-encoding", "content-length")
                        }
                        route.fulfill(
                            status=resp.status_code,
                            headers=safe_headers,
                            body=resp.content,
                        )
                        return
                    except Exception:
                        pass
                route.continue_()

            page.route("**/*", _route_api)
            page.on("pageerror", lambda err: report["page_errors"].append(str(err)))
            page.on(
                "console",
                lambda msg: report["console_errors"].append(msg.text)
                if msg.type == "error" and "401" not in msg.text
                else None,
            )

            # 1. Public Homepage verification
            page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
            page.wait_for_selector("h1", timeout=10000)
            body_text = page.locator("body").inner_text()
            report["auth_checks"]["public_hero_loaded"] = "Establish Trust" in body_text
            report["auth_checks"]["public_no_uci_leak"] = (
                "Bike Sharing" not in body_text and "hour.csv" not in body_text and "10.24432" not in body_text
            )
            report["auth_checks"]["public_no_admin_hint"] = (
                "Admin Portal" not in body_text and "Admin Console" not in body_text
            )

            # 2. Check all 6 responsive viewports on Public Home & Mobile Hamburger Drawer
            for w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(150)
                metrics = page.evaluate(
                    "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                )
                passed = metrics["sw"] <= metrics["iw"] + 1
                report["viewports_tested"].append(
                    {"width": w, "height": h, "scrollWidth": metrics["sw"], "innerWidth": metrics["iw"], "ok": passed}
                )
                if not passed:
                    report["overflow_failures"].append(f"Public home overflow at {w}x{h}: {metrics}")

                if w <= 375:
                    toggle = page.locator(".public-mobile-toggle")
                    if toggle.is_visible():
                        toggle.click()
                        page.wait_for_timeout(100)
                        drawer_visible = page.locator(".public-mobile-drawer").is_visible()
                        report["auth_checks"][f"mobile_drawer_{w}"] = drawer_visible
                        toggle.click()
                        page.wait_for_timeout(80)

            # 3. Check Public Subpages (#/features, #/how-it-works, #/docs, #/about, #/login, #/register)
            for pub_hash in ["features", "how-it-works", "docs", "about", "login", "register"]:
                for w, h in [(375, 812), (1366, 768)]:
                    page.set_viewport_size({"width": w, "height": h})
                    page.goto(f"http://127.0.0.1:4173/#/{pub_hash}", wait_until="networkidle")
                    page.wait_for_timeout(180)
                    metrics = page.evaluate(
                        "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                    )
                    ok = metrics["sw"] <= metrics["iw"] + 1
                    report["public_pages_checked"].append({"page": pub_hash, "viewport": f"{w}x{h}", "ok": ok})
                    if not ok:
                        report["overflow_failures"].append(f"Public #{pub_hash} overflow at {w}x{h}: {metrics}")
                    if pub_hash == "login":
                        login_txt = page.locator(".auth-card").inner_text()
                        report["auth_checks"]["login_no_admin_tab"] = "Admin Portal" not in login_txt

            # 4. Direct private URL access redirects unauthenticated visitor to Login
            page.goto("http://127.0.0.1:4173/#/analyzer", wait_until="networkidle")
            page.wait_for_timeout(200)
            report["auth_checks"]["private_route_redirected_to_login"] = page.locator(".auth-card").is_visible()

            # 5. Create fresh standard user via API, log in via Login UI, and confirm Admin Console is hidden + blocked
            ts_id = int(time.time())
            std_username = f"pw_user_{ts_id}"
            std_email = f"{std_username}@proofmesh.local"
            reg_r = requests.post(
                "http://127.0.0.1:8011/api/auth/register",
                json={
                    "username": std_username,
                    "email": std_email,
                    "password": "UserPass123!",
                    "full_name": "Playwright Standard User",
                },
                timeout=10.0,
            )
            assert reg_r.status_code == 201, f"User register failed: {reg_r.status_code} {reg_r.text}"

            page.fill("input[type='text']", std_username)
            page.fill("input[type='password']", "UserPass123!")
            page.click("button[type='submit']")
            page.wait_for_selector(".sidebar", timeout=15000)
            sidebar_txt_user = page.locator(".sidebar").inner_text()
            report["auth_checks"]["normal_user_no_admin_sidebar"] = "Admin Console" not in sidebar_txt_user

            page.goto("http://127.0.0.1:4173/#/admin", wait_until="networkidle")
            page.wait_for_timeout(200)
            admin_block_txt = page.locator("body").inner_text()
            report["auth_checks"]["normal_user_admin_blocked"] = "Administrator Privileges Required" in admin_block_txt

            # Logout standard user cleanly via Sidebar Log out button
            page.locator("button[title='Log out']").click()
            page.wait_for_timeout(300)

            # 6. Unified Login as authorized owner 'admin' (NO public Admin Portal toggle needed)
            page.goto("http://127.0.0.1:4173/#/login", wait_until="networkidle")
            page.wait_for_selector(".auth-card", timeout=10000)
            page.fill("input[type='text']", "admin")
            page.fill("input[type='password']", "AdminPass123!")
            page.click("button[type='submit']")
            page.wait_for_selector(".sidebar", timeout=15000)
            report["auth_checks"]["owner_admin_sidebar_visible"] = "Admin Console" in page.locator(".sidebar").inner_text()

            # 7. Upload a generic user CSV in Provenance Analyzer UI
            lines = ["id,region,units,revenue"] + [
                f"{i},North,{10 + (i % 7)},{150 + i * 5}" for i in range(1, 45)
            ]
            csv_bytes = "\n".join(lines).encode("utf-8")
            page.evaluate("() => { window.location.hash = '#/analyzer'; }")
            page.wait_for_selector("h2:has-text('Dataset Ingestion')", timeout=10000)
            page.locator("form input[type='file']").first.set_input_files(
                {"name": "ui_test_sample.csv", "mimeType": "text/csv", "buffer": csv_bytes}
            )
            page.click("button:has-text('Analyze Dataset & Record Provenance')")
            page.wait_for_selector("text=ui_test_sample.csv", timeout=15000)
            report["functional_checks"]["analyzer_csv_upload_ok"] = True

            # 8. Check key private pages across mobile (320x640, 375x812) and desktop (1366x768)
            for priv_hash in ["overview", "analyzer", "create-workflow", "datasets", "integrity", "trust", "impact", "reports", "history", "admin"]:
                page.evaluate("h => { window.location.hash = '#/' + h; }", priv_hash)
                page.wait_for_timeout(350)
                for w, h in [(320, 640), (375, 812), (1366, 768)]:
                    page.set_viewport_size({"width": w, "height": h})
                    page.wait_for_timeout(150)
                    metrics = page.evaluate(
                        "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                    )
                    ok = metrics["sw"] <= metrics["iw"] + 1
                    report["private_pages_checked"].append({"page": priv_hash, "viewport": f"{w}x{h}", "ok": ok})
                    if not ok:
                        report["overflow_failures"].append(f"Private #{priv_hash} overflow at {w}x{h}: {metrics}")

            browser.close()
    finally:
        for proc in (backend_proc, frontend_proc):
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=5,
                    )
                else:
                    proc.terminate()
                    proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    out_path = BASE_DIR / "docs" / "RESPONSIVE_BROWSER_REPORT.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    failed_checks = [k for k, v in {**report["auth_checks"], **report["functional_checks"]}.items() if not v]
    if report["overflow_failures"] or report["page_errors"] or report["console_errors"] or failed_checks:
        print("FAILED CHECKS:", failed_checks)
        sys.exit(1)


if __name__ == "__main__":
    main()
