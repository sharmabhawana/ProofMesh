import { ShieldCheck, Sun, Moon } from "lucide-react";
import { useTheme } from "../context/useTheme";

export default function AuthCardShell({
  onBackHome,
  title,
  subtitle,
  children,
  footer = null,
}) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div
      className="auth-page-container"
      style={{
        width: "100%",
        flex: 1,
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "24px",
        background: "var(--bg)",
        position: "relative",
      }}
    >
      {/* Subtle theme toggle matching public & workspace UI */}
      <button
        type="button"
        className="icon-button"
        onClick={toggleTheme}
        aria-label="Toggle color theme"
        title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
        style={{
          position: "absolute",
          top: "18px",
          right: "18px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
        }}
      >
        {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
      </button>

      <div
        className="auth-card"
        style={{
          width: "100%",
          maxWidth: "430px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "32px 28px",
          boxShadow: "var(--shadow)",
          margin: "0 auto",
        }}
      >
        {/* Clickable ProofMesh Shield Brand returning to Homepage */}
        <div style={{ textAlign: "center", marginBottom: "22px" }}>
          <button
            type="button"
            onClick={onBackHome}
            aria-label="Go to ProofMesh homepage"
            title="ProofMesh Home"
            style={{
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "10px",
              background: "none",
              border: "none",
              padding: "4px 8px",
              borderRadius: "10px",
              cursor: onBackHome ? "pointer" : "default",
              marginBottom: "14px",
            }}
          >
            <span
              style={{
                width: 40,
                height: 40,
                borderRadius: "11px",
                background: "#2563eb",
                color: "#fff",
                display: "grid",
                placeItems: "center",
                boxShadow: "0 4px 12px rgba(37, 99, 235, 0.28)",
              }}
            >
              <ShieldCheck size={22} />
            </span>
            <span
              style={{
                fontSize: "18px",
                fontWeight: 750,
                color: "var(--text)",
                letterSpacing: "-0.02em",
              }}
            >
              ProofMesh
            </span>
          </button>

          {title && (
            <h2
              style={{
                fontSize: "20px",
                fontWeight: 700,
                color: "var(--text)",
                margin: "0 0 6px",
                letterSpacing: "-0.015em",
              }}
            >
              {title}
            </h2>
          )}
          {subtitle && (
            <p
              style={{
                fontSize: "13px",
                color: "var(--muted)",
                margin: 0,
                lineHeight: 1.5,
              }}
            >
              {subtitle}
            </p>
          )}
        </div>

        {children}

        {footer && (
          <div
            style={{
              marginTop: "20px",
              paddingTop: "16px",
              borderTop: "1px solid var(--border)",
              textAlign: "center",
              fontSize: "13px",
              color: "var(--muted)",
            }}
          >
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
