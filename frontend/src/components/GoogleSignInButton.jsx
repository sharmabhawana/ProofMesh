import { useEffect, useRef, useState } from "react";
import authService from "../services/authService";
import { useAuth } from "../context/useAuth";
import { useTheme } from "../context/useTheme";

function GoogleLogoSvg({ muted = false }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      aria-hidden="true"
      style={{ opacity: muted ? 0.55 : 1, flexShrink: 0 }}
    >
      <path
        fill="#4285F4"
        d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47a5.53 5.53 0 0 1-2.4 3.63v3.01h3.88c2.27-2.09 3.54-5.17 3.54-8.88z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.07 7.94-2.91l-3.88-3.01c-1.08.72-2.46 1.15-4.06 1.15-3.12 0-5.77-2.11-6.72-4.96H1.28v3.1A12 12 0 0 0 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.27A7.2 7.2 0 0 1 4.9 12c0-.79.14-1.56.38-2.27V6.63H1.28A12 12 0 0 0 0 12c0 1.94.46 3.77 1.28 5.37l4-3.1z"
      />
      <path
        fill="#EA4335"
        d="M12 4.77c1.76 0 3.34.61 4.59 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.63l4 3.1C6.23 6.88 8.88 4.77 12 4.77z"
      />
    </svg>
  );
}

export default function GoogleSignInButton({
  portal = "unified",
  rememberMe = true,
  onSuccess,
  onError,
  onLinkingRequired,
}) {
  const { googleLogin } = useAuth();
  const { theme } = useTheme();
  const containerRef = useRef(null);
  const btnRef = useRef(null);
  const [clientId, setClientId] = useState("");
  const [configChecked, setConfigChecked] = useState(false);
  const [gsiReady, setGsiReady] = useState(false);

  useEffect(() => {
    let active = true;
    authService
      .getOAuthConfig()
      .then((cfg) => {
        if (!active) return;
        const envClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();
        // Require backend verification readiness before activating Google OAuth button
        if (cfg?.google_enabled && (cfg?.google_client_id || envClientId)) {
          setClientId(cfg.google_client_id || envClientId);
        } else {
          setClientId("");
        }
      })
      .catch(() => {
        if (active) setClientId("");
      })
      .finally(() => {
        if (active) setConfigChecked(true);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!clientId) return;
    let cancelled = false;

    const initGoogleButton = () => {
      if (cancelled || !window.google?.accounts?.id || !btnRef.current) return;
      try {
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: async (response) => {
            if (!response?.credential) {
              if (onError) onError("Google sign-in was cancelled.");
              return;
            }
            try {
              const data = await googleLogin(response.credential, portal, rememberMe);
              if (onSuccess) onSuccess(data);
            } catch (err) {
              const detail = err?.response?.data?.detail;
              if (
                err?.response?.status === 409 &&
                detail &&
                typeof detail === "object" &&
                (detail.linking_required || detail.code === "linking_required")
              ) {
                if (onLinkingRequired) {
                  onLinkingRequired({
                    credential: response.credential,
                    email: detail.email,
                    message: detail.message,
                  });
                } else if (onError) {
                  onError(
                    detail.message ||
                      "An account with this email already exists. Please sign in with your password to link Google Sign-In."
                  );
                }
                return;
              }
              const msg =
                (typeof detail === "string" ? detail : detail?.message) ||
                "Google authentication could not be verified. Please try again.";
              if (onError) onError(msg);
            }
          },
        });
        btnRef.current.innerHTML = "";
        const slotWidth = Math.min(
          372,
          Math.max(240, (containerRef.current?.offsetWidth || 350) - 2)
        );
        window.google.accounts.id.renderButton(btnRef.current, {
          theme: theme === "dark" ? "filled_black" : "outline",
          size: "large",
          shape: "rectangular",
          text: "continue_with",
          width: slotWidth,
          logo_alignment: "center",
        });
        setGsiReady(true);
      } catch {
        setGsiReady(false);
        if (onError) {
          onError("Google authentication failed to initialize in this browser.");
        }
      }
    };

    if (window.google?.accounts?.id) {
      initGoogleButton();
      return () => {
        cancelled = true;
      };
    }

    const existing = document.querySelector(
      'script[src="https://accounts.google.com/gsi/client"]'
    );
    const script = existing || document.createElement("script");
    if (!existing) {
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      document.head.appendChild(script);
    }
    const handleLoadError = () => {
      if (!cancelled) setGsiReady(false);
    };
    script.addEventListener("load", initGoogleButton);
    script.addEventListener("error", handleLoadError);
    return () => {
      cancelled = true;
      script.removeEventListener("load", initGoogleButton);
      script.removeEventListener("error", handleLoadError);
    };
  }, [clientId, portal, rememberMe, theme, googleLogin, onSuccess, onError, onLinkingRequired]);

  if (!configChecked) {
    return (
      <button
        type="button"
        disabled
        aria-disabled="true"
        style={{
          width: "100%",
          height: "44px",
          borderRadius: "9px",
          border: "1px solid var(--border)",
          background: "var(--panel-soft)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: "10px",
          fontSize: "13.5px",
          fontWeight: 600,
          color: "var(--muted)",
          cursor: "wait",
          opacity: 0.78,
        }}
      >
        <GoogleLogoSvg muted />
        <span>Continue with Google</span>
      </button>
    );
  }

  if (!clientId) {
    return (
      <div style={{ width: "100%" }}>
        <button
          type="button"
          disabled
          aria-disabled="true"
          style={{
            width: "100%",
            height: "44px",
            borderRadius: "9px",
            border: "1px solid var(--border)",
            background: "var(--panel-soft)",
            color: "var(--muted)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "10px",
            fontSize: "13.5px",
            fontWeight: 600,
            cursor: "not-allowed",
            opacity: 0.72,
          }}
        >
          <GoogleLogoSvg muted />
          <span>Continue with Google</span>
        </button>
        <p
          style={{
            fontSize: "11.5px",
            color: "var(--muted)",
            textAlign: "center",
            margin: "6px 0 0",
          }}
        >
          Google Sign-In is currently unavailable. Please continue with Email.
        </p>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      style={{
        width: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <div
        ref={btnRef}
        style={{
          width: "100%",
          minHeight: "44px",
          display: "flex",
          justifyContent: "center",
        }}
      />
      {!gsiReady && (
        <span style={{ fontSize: "11.5px", color: "var(--muted)", marginTop: "6px" }}>
          Loading Google authentication...
        </span>
      )}
    </div>
  );
}
