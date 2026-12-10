import { useEffect, useRef, useState } from "react";
import authService from "../services/authService";
import { useAuth } from "../context/useAuth";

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
  mode = "auth", // "auth" | "link"
  label = "Continue with Google",
  onSuccess,
  onError,
  onLinkingRequired,
}) {
  const { googleLogin, linkGoogle } = useAuth();
  const tokenClientRef = useRef(null);
  const handlersRef = useRef(null);
  useEffect(() => {
    handlersRef.current = {
      portal,
      rememberMe,
      mode,
      googleLogin,
      linkGoogle,
      onSuccess,
      onError,
      onLinkingRequired,
    };
  }, [portal, rememberMe, mode, googleLogin, linkGoogle, onSuccess, onError, onLinkingRequired]);

  const [clientId, setClientId] = useState("");
  const [configChecked, setConfigChecked] = useState(false);
  const [gsiReady, setGsiReady] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    authService
      .getOAuthConfig()
      .then((cfg) => {
        if (!active) return;
        const envClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();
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

    const initGoogleTokenClient = () => {
      if (cancelled) return;
      // Disable One Tap auto-selection and personalized Chrome profile buttons
      try {
        window.google?.accounts?.id?.disableAutoSelect?.();
      } catch {
        // Non-fatal
      }
      if (!window.google?.accounts?.oauth2?.initTokenClient) return;

      try {
        tokenClientRef.current = window.google.accounts.oauth2.initTokenClient({
          client_id: clientId,
          scope: "openid email profile",
          prompt: "select_account",
          callback: async (tokenResponse) => {
            const ctx = handlersRef.current;
            if (!tokenResponse || tokenResponse.error) {
              setSubmitting(false);
              const cancelledErr = tokenResponse?.error === "access_denied" || tokenResponse?.error === "popup_closed_by_user";
              if (ctx.onError) {
                ctx.onError(
                  cancelledErr
                    ? "Google sign-in was cancelled."
                    : tokenResponse?.error_description || "Google authentication failed. Please try again."
                );
              }
              return;
            }

            if (!tokenResponse.access_token) {
              setSubmitting(false);
              if (ctx.onError) ctx.onError("Google did not return a valid session token.");
              return;
            }

            try {
              const payload = { access_token: tokenResponse.access_token };
              const data =
                ctx.mode === "link"
                  ? await ctx.linkGoogle(payload)
                  : await ctx.googleLogin(payload, ctx.portal, ctx.rememberMe);
              if (ctx.onSuccess) ctx.onSuccess(data);
            } catch (err) {
              const detail = err?.response?.data?.detail;
              if (
                ctx.mode !== "link" &&
                err?.response?.status === 409 &&
                detail &&
                typeof detail === "object" &&
                (detail.linking_required || detail.code === "linking_required")
              ) {
                if (ctx.onLinkingRequired) {
                  ctx.onLinkingRequired({
                    access_token: tokenResponse.access_token,
                    email: detail.email,
                    message: detail.message,
                  });
                } else if (ctx.onError) {
                  ctx.onError(
                    detail.message ||
                      "An account with this email already exists. Enter your existing ProofMesh password to confirm linking Google Sign-In."
                  );
                }
                return;
              }
              const msg =
                (typeof detail === "string" ? detail : detail?.message) ||
                "Google authentication could not be verified. Please try again.";
              if (ctx.onError) ctx.onError(msg);
            } finally {
              setSubmitting(false);
            }
          },
          error_callback: () => {
            setSubmitting(false);
            if (handlersRef.current.onError) {
              handlersRef.current.onError("Google sign-in popup was closed or blocked by the browser.");
            }
          },
        });
        setGsiReady(true);
      } catch {
        setGsiReady(false);
        if (handlersRef.current.onError) {
          handlersRef.current.onError("Google authentication failed to initialize in this browser.");
        }
      }
    };

    if (window.google?.accounts?.oauth2) {
      initGoogleTokenClient();
      return () => {
        cancelled = true;
      };
    }

    const existing = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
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
    script.addEventListener("load", initGoogleTokenClient);
    script.addEventListener("error", handleLoadError);
    return () => {
      cancelled = true;
      script.removeEventListener("load", initGoogleTokenClient);
      script.removeEventListener("error", handleLoadError);
    };
  }, [clientId]);

  const handleGoogleClick = () => {
    if (onError) onError(null);
    if (!tokenClientRef.current) {
      if (onError) {
        onError("Google Sign-In is still initializing or blocked by browser privacy settings. Please wait a moment and try again.");
      }
      return;
    }
    setSubmitting(true);
    try {
      tokenClientRef.current.requestAccessToken({ prompt: "select_account" });
    } catch {
      setSubmitting(false);
      if (onError) {
        onError("Unable to open the Google account selector. Please check popup permissions and try again.");
      }
    }
  };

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
        <span>{label}</span>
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
          <span>{label}</span>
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
    <button
      type="button"
      onClick={handleGoogleClick}
      disabled={submitting}
      aria-busy={submitting}
      data-gsi-ready={gsiReady ? "true" : "false"}
      style={{
        width: "100%",
        height: "44px",
        borderRadius: "9px",
        border: "1px solid var(--border)",
        background: "var(--panel-soft)",
        color: "var(--text)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: "10px",
        fontSize: "13.5px",
        fontWeight: 600,
        cursor: submitting ? "wait" : "pointer",
        opacity: submitting ? 0.78 : 1,
        transition: "border-color 0.15s ease, background-color 0.15s ease",
      }}
    >
      <GoogleLogoSvg muted={submitting} />
      <span>{submitting ? "Connecting with Google..." : label}</span>
    </button>
  );
}
