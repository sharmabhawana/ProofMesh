import { useState } from "react";
import {
  Mail,
  ArrowLeft,
  CheckCircle,
  AlertCircle,
  Loader,
} from "lucide-react";
import authService from "../services/authService";
import AuthCardShell from "../components/AuthCardShell";

export default function ForgotPassword({ onBackToLogin, onBackHome }) {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanEmail = email.trim().toLowerCase();

    if (!cleanEmail) {
      setError("Please enter your email address.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      await authService.forgotPassword(cleanEmail);
      setSubmitted(true);
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        "Unable to process reset request right now. Please try again shortly.";
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCardShell
      onBackHome={onBackHome}
      title="Reset your password"
      subtitle="Enter your registered email address and we will send you a password reset link."
      footer={
        <>
          Remember your password?{" "}
          <button
            type="button"
            onClick={() => onBackToLogin && onBackToLogin("user")}
            style={{
              background: "none",
              border: "none",
              color: "#2563eb",
              fontWeight: 650,
              cursor: "pointer",
              padding: 0,
            }}
          >
            Back to Sign In
          </button>
        </>
      }
    >
      {submitted ? (
        <div style={{ textAlign: "center" }}>
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: "12px",
              padding: "20px 16px",
              background: "rgba(16, 185, 129, 0.08)",
              border: "1px solid rgba(16, 185, 129, 0.25)",
              borderRadius: "10px",
              marginBottom: "18px",
            }}
          >
            <CheckCircle size={32} style={{ color: "#10b981" }} />
            <div>
              <p style={{ color: "#10b981", fontWeight: 650, fontSize: "14px", margin: "0 0 6px" }}>
                Check your inbox
              </p>
              <p style={{ color: "var(--muted)", fontSize: "12.5px", lineHeight: 1.55, margin: 0 }}>
                If an account matches that email address, a password reset link has been sent (valid for 15 minutes).
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onBackToLogin && onBackToLogin("user")}
            style={{
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "8px",
              width: "100%",
              height: "44px",
              borderRadius: "9px",
              border: "1px solid var(--border)",
              background: "var(--panel-soft)",
              color: "var(--text)",
              fontSize: "13.5px",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            <ArrowLeft size={15} />
            <span>Back to Sign In</span>
          </button>
        </div>
      ) : (
        <>
          {error && (
            <div
              role="alert"
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: "10px",
                padding: "11px 13px",
                background: "rgba(239, 68, 68, 0.1)",
                border: "1px solid rgba(239, 68, 68, 0.25)",
                borderRadius: "8px",
                color: "#ef4444",
                fontSize: "12.5px",
                lineHeight: 1.45,
                marginBottom: "18px",
              }}
            >
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "15px" }}>
            <div>
              <label
                htmlFor="forgot-email"
                style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "6px" }}
              >
                Email Address
              </label>
              <div style={{ position: "relative" }}>
                <Mail
                  size={16}
                  style={{
                    position: "absolute",
                    left: "13px",
                    top: "50%",
                    transform: "translateY(-50%)",
                    color: "var(--muted)",
                  }}
                />
                <input
                  id="forgot-email"
                  type="email"
                  placeholder="name@example.com"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  disabled={loading}
                  style={{
                    width: "100%",
                    padding: "10px 14px 10px 38px",
                    borderRadius: "9px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13.5px",
                    outline: "none",
                    boxSizing: "border-box",
                  }}
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "8px",
                width: "100%",
                height: "44px",
                borderRadius: "9px",
                border: "none",
                background: "#2563eb",
                color: "#fff",
                fontSize: "13.5px",
                fontWeight: 650,
                cursor: loading ? "not-allowed" : "pointer",
                opacity: loading ? 0.75 : 1,
                boxShadow: "0 2px 8px rgba(37, 99, 235, 0.24)",
              }}
            >
              {loading ? (
                <>
                  <Loader size={15} className="spin" />
                  <span>Sending reset link...</span>
                </>
              ) : (
                <>
                  <Mail size={15} />
                  <span>Send Reset Link</span>
                </>
              )}
            </button>
          </form>
        </>
      )}
    </AuthCardShell>
  );
}
