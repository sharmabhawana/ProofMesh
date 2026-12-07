"""
ProofMesh — Automated Responsive & End-to-End Browser Verification Script

Tests rendered layout, horizontal overflow (scrollWidth <= innerWidth),
console errors, public website browsing, mobile collapsible menu, auth gating,
authenticated private pages, and owner-only Admin UI across 10 viewports:
320x640, 375x812, 390x844, 430x932, 768x1024, 1024x768, 1280x800, 1366x768, 1440x900, 1920x1080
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
    (390, 844),
    (430, 932),
    (768, 1024),
    (1024, 768),
    (1280, 800),
    (1366, 768),
    (1440, 900),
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

    backend_proc = subprocess.Popen(
        [py_exe, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8011"],
        cwd=str(BASE_DIR),
        env=env_backend,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    frontend_proc = subprocess.Popen(
        ["npx.cmd" if os.name == "nt" else "npx", "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    report = {
        "viewports_tested": [],
        "public_pages_checked": [],
        "private_pages_checked": [],
        "console_errors": [],
        "page_errors": [],
        "overflow_failures": [],
        "auth_checks": {},
    }

    try:
        _wait_http("http://127.0.0.1:8011/health", timeout=30.0)
        _wait_http("http://127.0.0.1:4173/", timeout=25.0)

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

            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            # Point frontend API requests transparently if running against local backend?
            # Note: Vite preview build uses VITE_API_BASE_URL from frontend/.env or 127.0.0.1:8000;
            # let's route 127.0.0.1:8000 or proofmesh-backend.onrender.com -> 127.0.0.1:8011 during browser test
            def _route_api(route):
                url = route.request.url
                if ":8000/api/" in url or ":8000/health" in url or "proofmesh-backend.onrender.com/" in url:
                    target = (
                        url.replace("https://proofmesh-backend.onrender.com", "http://127.0.0.1:8011")
                        .replace("http://127.0.0.1:8000", "http://127.0.0.1:8011")
                    )
                    try:
                        headers = dict(route.request.headers)
                        headers.pop("host", None)
                        resp = requests.request(
                            method=route.request.method,
                            url=target,
                            headers=headers,
                            data=route.request.post_data_buffer,
                            timeout=10.0,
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

            # 1. Public Homepage check (NO login forced!)
            page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
            page.wait_for_selector("h1", timeout=10000)
            hero_text = page.locator("h1").inner_text()
            report["auth_checks"]["public_hero_loaded"] = "Establish Trust" in hero_text

            # 2. Check all 10 responsive viewports on Public Home & Mobile Hamburger Drawer
            for w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(150)
                metrics = page.evaluate(
                    "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                )
                passed = metrics["sw"] <= metrics["iw"] + 1
                report["viewports_tested"].append({"width": w, "height": h, "scrollWidth": metrics["sw"], "innerWidth": metrics["iw"], "ok": passed})
                if not passed:
                    report["overflow_failures"].append(f"Public home overflow at {w}x{h}: {metrics}")

                if w <= 430:
                    toggle = page.locator(".public-mobile-toggle")
                    if toggle.is_visible():
                        toggle.click()
                        page.wait_for_timeout(100)
                        drawer_visible = page.locator(".public-mobile-drawer").is_visible()
                        report["auth_checks"][f"mobile_drawer_{w}"] = drawer_visible
                        toggle.click()
                        page.wait_for_timeout(80)

            # 3. Check Public Subpages (#/features, #/how-it-works, #/docs, #/about, #/login, #/register) at 375x812 and 1440x900
            for pub_hash in ["features", "how-it-works", "docs", "about", "login", "register"]:
                for w, h in [(375, 812), (1440, 900)]:
                    page.set_viewport_size({"width": w, "height": h})
                    page.goto(f"http://127.0.0.1:4173/#/{pub_hash}", wait_until="networkidle")
                    page.wait_for_timeout(200)
                    metrics = page.evaluate(
                        "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                    )
                    ok = metrics["sw"] <= metrics["iw"] + 1
                    report["public_pages_checked"].append({"page": pub_hash, "viewport": f"{w}x{h}", "ok": ok})
                    if not ok:
                        report["overflow_failures"].append(f"Public #{pub_hash} overflow at {w}x{h}: {metrics}")

            # 4. Direct private URL access redirects unauthenticated visitor to Login
            page.goto("http://127.0.0.1:4173/#/analyzer", wait_until="networkidle")
            page.wait_for_timeout(250)
            report["auth_checks"]["private_route_redirected_to_login"] = page.locator(".auth-card").is_visible()

            # 5. Sign in via Login form as admin / AdminPass123! on Admin Portal tab
            page.locator("button:has-text('Admin Portal')").click()
            page.fill("input[type='text']", "admin")
            page.fill("input[type='password']", "AdminPass123!")
            page.click("button[type='submit']")
            page.wait_for_selector(".sidebar", timeout=15000)
            report["auth_checks"]["authenticated_sidebar_visible"] = True

            # 6. Check key private pages across mobile (375x812, 320x640) and desktop (1440x900)
            for priv_hash in ["overview", "analyzer", "create-workflow", "datasets", "integrity", "trust", "impact", "reports", "history", "admin"]:
                for w, h in [(320, 640), (375, 812), (1440, 900)]:
                    page.set_viewport_size({"width": w, "height": h})
                    page.goto(f"http://127.0.0.1:4173/#/{priv_hash}", wait_until="networkidle")
                    page.wait_for_timeout(350)
                    metrics = page.evaluate(
                        "() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })"
                    )
                    ok = metrics["sw"] <= metrics["iw"] + 1
                    report["private_pages_checked"].append({"page": priv_hash, "viewport": f"{w}x{h}", "ok": ok})
                    if not ok:
                        report["overflow_failures"].append(f"Private #{priv_hash} overflow at {w}x{h}: {metrics}")

            browser.close()
    finally:
        backend_proc.terminate()
        frontend_proc.terminate()
        try:
            backend_proc.wait(timeout=5)
        except Exception:
            backend_proc.kill()
        try:
            frontend_proc.wait(timeout=5)
        except Exception:
            frontend_proc.kill()

    out_path = BASE_DIR / "docs" / "RESPONSIVE_BROWSER_REPORT.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["overflow_failures"] or report["page_errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
