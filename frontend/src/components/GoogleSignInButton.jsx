import { useEffect, useRef, useState } from "react";
import authService from "../services/authService";
import { useAuth } from "../context/useAuth";

export default function GoogleSignInButton({ portal = "user", onSuccess, onError }) {
  const { googleLogin } = useAuth();
  const btnRef = useRef(null);
  const [clientId, setClientId] = useState(() => import.meta.env.VITE_GOOGLE_CLIENT_ID || "");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;
    authService
      .getOAuthConfig()
      .then((cfg) => {
        if (!active) return;
        if (cfg?.google_enabled && cfg?.google_client_id) {
          setClientId(cfg.google_client_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!clientId) return;
    let cancelled = false;

    const initGoogleButton = () => {
      if (cancelled || !window.google?.accounts?.id || !btnRef.current) return;
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: async (response) => {
          if (!response?.credential) return;
          try {
            const data = await googleLogin(response.credential, portal);
            if (onSuccess) onSuccess(data);
          } catch (err) {
            const msg =
              err?.response?.data?.detail || "Google authentication failed. Please try again.";
            if (onError) onError(msg);
          }
        },
      });
      btnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(btnRef.current, {
        theme: "outline",
        size: "large",
        shape: "rectangular",
        text: "continue_with",
        width: 320,
      });
      setReady(true);
    };

    if (window.google?.accounts?.id) {
      initGoogleButton();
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
    script.addEventListener("load", initGoogleButton);
    return () => {
      cancelled = true;
      script.removeEventListener("load", initGoogleButton);
    };
  }, [clientId, portal, googleLogin, onSuccess, onError]);

  if (!clientId) {
    return (
      <div
        style={{
          marginTop: "12px",
          padding: "10px 12px",
          borderRadius: "8px",
          border: "1px dashed var(--border)",
          background: "var(--panel-soft)",
          fontSize: "11.5px",
          color: "var(--muted)",
          textAlign: "center",
        }}
      >
        <strong>Continue with Google:</strong> Requires <code>GOOGLE_OAUTH_CLIENT_ID</code> in Render / Google Cloud Console OAuth 2.0 configuration.
      </div>
    );
  }

  return (
    <div style={{ marginTop: "12px", display: "flex", flexDirection: "column", alignItems: "center", gap: "6px" }}>
      <div ref={btnRef} style={{ minHeight: "42px", display: "flex", justifyContent: "center" }} />
      {!ready && (
        <span style={{ fontSize: "11px", color: "var(--muted)" }}>Loading Google Sign-In...</span>
      )}
    </div>
  );
}
