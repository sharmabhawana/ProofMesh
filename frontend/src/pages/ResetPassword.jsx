import { useState } from "react";
import {
  Lock,
  Eye,
  EyeOff,
  CheckCircle,
  Check,
  AlertCircle,
  ArrowLeft,
  Loader,
  KeyRound,
} from "lucide-react";
import authService from "../services/authService";
import AuthCardShell from "../components/AuthCardShell";

const PASSWORD_RULES = [
  { label: "At least 8 characters", test: (p) => p.length >= 8 },
  { label: "Uppercase letter (A-Z)", test: (p) => /[A-Z]/.test(p) },
  { label: "Lowercase letter (a-z)", test: (p) => /[a-z]/.test(p) },
  { label: "Number (0-9)", test: (p) => /[0-9]/.test(p) },
  { label: "Special character (!@#$%…)", test: (p) => /[^A-Za-z0-9]/.test(p) },
];

export default function ResetPassword({ onBackToLogin, onBackHome, defaultMode = "user" }) {
  const [token] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("token") || "";
  });

  const [mode] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get("mode") || defaultMode || "user";
  });

  const isAdmin = mode === "admin";
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState(() =>
    token ? null : "Invalid or missing reset link. Please request a new password reset."
  );

  const allRulesMet = PASSWORD_RULES.every((r) => r.test(newPassword));

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!token) {
      setError("Invalid reset link. Please request a new password reset.");
      return;
    }

    if (!allRulesMet) {
      setError("Password does not meet all security requirements below.");
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match. Please re-enter.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      if (isAdmin) {
        await authService.adminResetPassword(token, newPassword);
      } else {
        await authService.resetPassword(token, newPassword);
      }
      setSuccess(true);
      window.history.replaceState({}, "", window.location.pathname);
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        "Reset link is invalid or expired. Please request a new password reset.";
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCardShell
      onBackHome={onBackHome}
      title="Set a new password"
      subtitle="Choose a strong password for your ProofMesh account."
      footer={
        <button
          type="button"
          onClick={() => onBackToLogin && onBackToLogin("user")}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            background: "none",
            border: "none",
            color: "#2563eb",
            fontWeight: 650,
            cursor: "pointer",
            padding: 0,
            fontSize: "13px",
          }}
        >
          <ArrowLeft size={14} />
          <span>Back to Sign In</span>
        </button>
      }
    >
      {success ? (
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
            <CheckCircle size={34} style={{ color: "#10b981" }} />
            <div>
              <p style={{ color: "#10b981", fontWeight: 650, fontSize: "14px", margin: "0 0 6px" }}>
                Password updated successfully
              </p>
              <p style={{ color: "var(--muted)", fontSize: "12.5px", lineHeight: 1.55, margin: 0 }}>
                Your password has been changed. You can now sign in with your new credentials.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onBackToLogin && onBackToLogin("user")}
            style={{
              width: "100%",
              height: "44px",
              borderRadius: "9px",
              border: "none",
              background: "#2563eb",
              color: "#fff",
              fontSize: "13.5px",
              fontWeight: 650,
              cursor: "pointer",
            }}
          >
            Sign In to ProofMesh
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
              <label htmlFor="reset-new-password" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "6px" }}>
                New Password
              </label>
              <div style={{ position: "relative" }}>
                <Lock size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
                <input
                  id="reset-new-password"
                  type={showNew ? "text" : "password"}
                  placeholder="Enter new password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  disabled={loading || !token}
                  style={{
                    width: "100%",
                    padding: "10px 42px 10px 38px",
                    borderRadius: "9px",
                    border: "1px solid var(--border)",
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13.5px",
                    outline: "none",
                    boxSizing: "border-box",
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowNew((v) => !v)}
                  aria-label={showNew ? "Hide password" : "Show password"}
                  style={{ position: "absolute", right: "10px", top: "50%", transform: "translateY(-50%)", background: "none", border: "none", color: "var(--muted)", cursor: "pointer", padding: "4px", display: "grid", placeItems: "center" }}
                >
                  {showNew ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>

              <ul style={{ margin: "8px 0 0", padding: 0, listStyle: "none", display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 8px" }}>
                {PASSWORD_RULES.map((rule) => {
                  const met = rule.test(newPassword);
                  return (
                    <li
                      key={rule.label}
                      style={{ display: "flex", alignItems: "center", gap: "5px", fontSize: "11px", color: met ? "#10b981" : "var(--muted)" }}
                    >
                      <Check size={11} strokeWidth={2.8} style={{ opacity: met ? 1 : 0.4, flexShrink: 0 }} />
                      <span>{rule.label}</span>
                    </li>
                  );
                })}
              </ul>
            </div>

            <div>
              <label htmlFor="reset-confirm-password" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "6px" }}>
                Confirm Password
              </label>
              <div style={{ position: "relative" }}>
                <Lock size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
                <input
                  id="reset-confirm-password"
                  type={showConfirm ? "text" : "password"}
                  placeholder="Re-enter new password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  disabled={loading || !token}
                  style={{
                    width: "100%",
                    padding: "10px 42px 10px 38px",
                    borderRadius: "9px",
                    border: `1px solid ${confirmPassword && confirmPassword !== newPassword ? "rgba(239,68,68,0.5)" : "var(--border)"}`,
                    background: "var(--panel-soft)",
                    color: "var(--text)",
                    fontSize: "13.5px",
                    outline: "none",
                    boxSizing: "border-box",
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  aria-label={showConfirm ? "Hide password" : "Show password"}
                  style={{ position: "absolute", right: "10px", top: "50%", transform: "translateY(-50%)", background: "none", border: "none", color: "var(--muted)", cursor: "pointer", padding: "4px", display: "grid", placeItems: "center" }}
                >
                  {showConfirm ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {confirmPassword && confirmPassword !== newPassword && (
                <p style={{ color: "#ef4444", fontSize: "11px", marginTop: "5px", marginBottom: 0 }}>
                  Passwords do not match.
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading || !token}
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
                cursor: loading || !token ? "not-allowed" : "pointer",
                opacity: loading || !token ? 0.75 : 1,
                boxShadow: "0 2px 8px rgba(37, 99, 235, 0.24)",
              }}
            >
              {loading ? (
                <>
                  <Loader size={15} className="spin" />
                  <span>Updating password...</span>
                </>
              ) : (
                <>
                  <KeyRound size={15} />
                  <span>Update Password</span>
                </>
              )}
            </button>
          </form>
        </>
      )}
    </AuthCardShell>
  );
}
