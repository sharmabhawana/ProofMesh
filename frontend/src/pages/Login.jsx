import { useState } from "react";
import {
  ShieldCheck,
  Lock,
  User,
  Eye,
  EyeOff,
  AlertCircle,
  ArrowRight,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import GoogleSignInButton from "../components/GoogleSignInButton";

export default function Login({
  onSwitchToRegister,
  onLoginSuccess,
  onForgotPassword,
  onBackHome,
}) {
  const { login } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanIdentifier = identifier.trim();

    if (!cleanIdentifier || !password) {
      setError("Please provide your email/username and password.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await login(cleanIdentifier, password, "unified");
      const user = data?.user;
      if (onLoginSuccess) {
        onLoginSuccess(user?.role === "admin" ? "admin" : "overview");
      }
    } catch (err) {
      const detail = err?.response?.data?.detail;
      if (detail) {
        setError(typeof detail === "string" ? detail : JSON.stringify(detail));
      } else if (err?.code === "ECONNABORTED" || !err?.response) {
        setError(
          "Unable to reach the ProofMesh authentication server. Please check your connection and try again."
        );
      } else {
        setError("Invalid email/username or password. Please verify your credentials.");
      }
    } finally {
      setLoading(false);
    }
  };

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
      }}
    >
      <div
        className="auth-card"
        style={{
          width: "100%",
          maxWidth: "430px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "16px",
          padding: "36px 32px",
          boxShadow: "var(--shadow)",
          margin: "0 auto",
        }}
      >
        {/* Brand Header */}
        <div style={{ textAlign: "center", marginBottom: "24px" }}>
          <div
            style={{
              width: 50,
              height: 50,
              borderRadius: "14px",
              background: "linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%)",
              color: "#fff",
              display: "grid",
              placeItems: "center",
              margin: "0 auto 14px",
              boxShadow: "0 6px 18px rgba(59, 130, 246, 0.3)",
            }}
          >
            <ShieldCheck size={26} />
          </div>

          <h2 style={{ fontSize: "21px", fontWeight: 750, color: "var(--text)", margin: 0 }}>
            Sign in to ProofMesh
          </h2>
          <p style={{ fontSize: "12.5px", color: "var(--muted)", marginTop: "6px" }}>
            Access verifiable data provenance, AI workflows, and audit reports.
          </p>
        </div>

        {/* Error notification */}
        {error && (
          <div
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: "10px",
              padding: "12px 14px",
              background: "rgba(239, 68, 68, 0.1)",
              border: "1px solid rgba(239, 68, 68, 0.25)",
              borderRadius: "8px",
              color: "#ef4444",
              fontSize: "12px",
              lineHeight: 1.5,
              marginBottom: "20px",
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{error}</span>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div>
            <label
              style={{
                display: "block",
                fontSize: "12px",
                fontWeight: 650,
                color: "var(--text)",
                marginBottom: "6px",
              }}
            >
              Email Address or Username
            </label>
            <div style={{ position: "relative" }}>
              <User
                size={16}
                style={{
                  position: "absolute",
                  left: "14px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "var(--muted)",
                }}
              />
              <input
                type="text"
                placeholder="you@example.com"
                autoComplete="username"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                required
                style={{
                  width: "100%",
                  padding: "11px 14px 11px 40px",
                  borderRadius: "9px",
                  border: "1px solid var(--border)",
                  background: "var(--panel-soft)",
                  color: "var(--text)",
                  fontSize: "13px",
                  outline: "none",
                  boxSizing: "border-box",
                }}
              />
            </div>
          </div>

          <div>
            <label
              style={{
                display: "block",
                fontSize: "12px",
                fontWeight: 650,
                color: "var(--text)",
                marginBottom: "6px",
              }}
            >
              Password
            </label>
            <div style={{ position: "relative" }}>
              <Lock
                size={16}
                style={{
                  position: "absolute",
                  left: "14px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "var(--muted)",
                }}
              />
              <input
                type={showPassword ? "text" : "password"}
                placeholder="Enter your password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                style={{
                  width: "100%",
                  padding: "11px 42px 11px 40px",
                  borderRadius: "9px",
                  border: "1px solid var(--border)",
                  background: "var(--panel-soft)",
                  color: "var(--text)",
                  fontSize: "13px",
                  outline: "none",
                  boxSizing: "border-box",
                }}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={{
                  position: "absolute",
                  right: "12px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  background: "none",
                  border: "none",
                  color: "var(--muted)",
                  cursor: "pointer",
                  padding: "4px",
                  display: "grid",
                  placeItems: "center",
                }}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          {onForgotPassword && (
            <div style={{ textAlign: "right", marginTop: "-6px" }}>
              <button
                type="button"
                onClick={() => onForgotPassword("user")}
                style={{
                  background: "none",
                  border: "none",
                  color: "var(--accent)",
                  fontSize: "12px",
                  cursor: "pointer",
                  padding: 0,
                  fontWeight: 600,
                }}
              >
                Forgot password?
              </button>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "8px",
              width: "100%",
              padding: "12px",
              borderRadius: "9px",
              border: "none",
              background: "linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)",
              color: "#fff",
              fontSize: "13px",
              fontWeight: 650,
              cursor: loading ? "not-allowed" : "pointer",
              opacity: loading ? 0.75 : 1,
              marginTop: "2px",
              boxShadow: "0 4px 14px rgba(37, 99, 235, 0.25)",
            }}
          >
            <span>{loading ? "Signing in..." : "Continue with Email"}</span>
            <ArrowRight size={16} />
          </button>
        </form>

        <GoogleSignInButton
          portal="unified"
          onSuccess={(data) => {
            if (onLoginSuccess) {
              onLoginSuccess(data?.user?.role === "admin" ? "admin" : "overview");
            }
          }}
          onError={(msg) => setError(msg)}
        />

        {onBackHome && (
          <div style={{ textAlign: "center", marginTop: "14px" }}>
            <button
              type="button"
              onClick={onBackHome}
              style={{
                background: "none",
                border: "none",
                fontSize: "12px",
                color: "var(--muted)",
                textDecoration: "underline",
                cursor: "pointer",
              }}
            >
              ← Return to Home
            </button>
          </div>
        )}

        {/* Register link */}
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
          New to ProofMesh?{" "}
          <button
            type="button"
            onClick={onSwitchToRegister}
            style={{
              background: "none",
              border: "none",
              color: "var(--accent)",
              fontWeight: 650,
              cursor: "pointer",
              padding: 0,
            }}
          >
            Create an account
          </button>
        </div>
      </div>
    </div>
  );
}
