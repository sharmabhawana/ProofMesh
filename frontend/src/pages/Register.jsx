import { useState } from "react";
import {
  Lock,
  Mail,
  User,
  Eye,
  EyeOff,
  AlertCircle,
  Check,
  CheckCircle2,
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import AuthCardShell from "../components/AuthCardShell";
import GoogleSignInButton from "../components/GoogleSignInButton";
import GoogleLinkForm from "../components/GoogleLinkForm";

const PASSWORD_REQUIREMENTS = [
  { label: "At least 8 characters", test: (p) => p.length >= 8 },
  { label: "One uppercase letter (A-Z)", test: (p) => /[A-Z]/.test(p) },
  { label: "One lowercase letter (a-z)", test: (p) => /[a-z]/.test(p) },
  { label: "One number (0-9)", test: (p) => /[0-9]/.test(p) },
  { label: "One special character (!@#$%…)", test: (p) => /[!@#$%^&*()_\-+={}[\]|:;"'<>,.?/~`]/.test(p) },
];

export default function Register({ onSwitchToLogin, onBackHome, onLoginSuccess }) {
  const { register, login } = useAuth();
  const [authStep, setAuthStep] = useState("choose"); // "choose" | "email" | "link"
  const [linkPrompt, setLinkPrompt] = useState(null);
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    const cleanFullName = fullName.trim();
    const cleanUsername = username.trim();
    const cleanEmail = email.trim().toLowerCase();

    if (!cleanFullName || !cleanUsername || !cleanEmail || !password || !confirmPassword) {
      setError("Please fill in all required fields.");
      return;
    }

    if (cleanUsername.length < 3 || cleanUsername.length > 50) {
      setError("Username must be between 3 and 50 characters long.");
      return;
    }

    if (!/^[a-zA-Z0-9_.-]+$/.test(cleanUsername)) {
      setError("Username can only contain letters, numbers, underscores, dots, or hyphens.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    if (password.length > 128) {
      setError("Password cannot exceed 128 characters.");
      return;
    }

    const failedRule = PASSWORD_REQUIREMENTS.find((r) => !r.test(password));
    if (failedRule) {
      setError(`Password requirement not met: ${failedRule.label}.`);
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match. Please re-enter.");
      return;
    }

    setLoading(true);
    try {
      await register(cleanUsername, cleanEmail, password, cleanFullName);
      try {
        const authData = await login(cleanEmail, password, "unified", true);
        if (onLoginSuccess) {
          onLoginSuccess(authData?.user?.role === "admin" ? "admin" : "overview");
          return;
        }
      } catch {
        // Fallback cleanly to manual sign-in state if immediate session creation fails
      }
      setSuccess(true);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      if (detail) {
        setError(typeof detail === "string" ? detail : JSON.stringify(detail));
      } else if (err?.code === "ECONNABORTED" || !err?.response) {
        setError("Unable to reach the ProofMesh registration server. Please try again.");
      } else {
        setError("Registration failed. An account with this email or username may already exist.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCardShell
      onBackHome={onBackHome}
      title="Create your ProofMesh account"
      subtitle="Join ProofMesh to explore verifiable AI provenance and trust."
      footer={
        <>
          Already have an account?{" "}
          <button
            type="button"
            onClick={onSwitchToLogin}
            style={{
              background: "none",
              border: "none",
              color: "#2563eb",
              fontWeight: 650,
              cursor: "pointer",
              padding: 0,
            }}
          >
            Sign in
          </button>
        </>
      }
    >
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

      {success ? (
        <div style={{ textAlign: "center", padding: "12px 0" }}>
          <div
            style={{
              width: 56,
              height: 56,
              borderRadius: "50%",
              background: "rgba(16, 185, 129, 0.14)",
              color: "#10b981",
              display: "grid",
              placeItems: "center",
              margin: "0 auto 14px",
            }}
          >
            <CheckCircle2 size={30} />
          </div>
          <h3 style={{ fontSize: "17px", fontWeight: 700, color: "var(--text)", margin: "0 0 6px" }}>
            Account created successfully
          </h3>
          <p style={{ fontSize: "13px", color: "var(--muted)", margin: "0 0 20px", lineHeight: 1.5 }}>
            Your ProofMesh workspace is ready. Sign in with your new credentials to get started.
          </p>
          <button
            type="button"
            onClick={onSwitchToLogin}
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
            Continue to Sign In
          </button>
        </div>
      ) : authStep === "choose" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          <GoogleSignInButton
            portal="unified"
            rememberMe={true}
            onSuccess={(data) => {
              if (onLoginSuccess) {
                onLoginSuccess(data?.user?.role === "admin" ? "admin" : "overview");
              }
            }}
            onLinkingRequired={(promptData) => {
              setError(null);
              setLinkPrompt(promptData);
              setAuthStep("link");
            }}
            onError={(msg) => setError(msg)}
          />

          <div style={{ display: "flex", alignItems: "center", gap: "12px", margin: "2px 0" }}>
            <div style={{ flex: 1, height: "1px", background: "var(--border)" }} />
            <span style={{ fontSize: "11.5px", fontWeight: 650, color: "var(--muted)", letterSpacing: "0.06em" }}>
              OR
            </span>
            <div style={{ flex: 1, height: "1px", background: "var(--border)" }} />
          </div>

          <button
            type="button"
            onClick={() => {
              setError(null);
              setAuthStep("email");
            }}
            style={{
              width: "100%",
              height: "44px",
              borderRadius: "9px",
              border: "none",
              background: "#2563eb",
              color: "#ffffff",
              fontSize: "13.5px",
              fontWeight: 650,
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "9px",
              boxShadow: "0 2px 8px rgba(37, 99, 235, 0.24)",
            }}
          >
            <Mail size={16} />
            <span>Sign up with Email</span>
          </button>
        </div>
      ) : authStep === "link" && linkPrompt ? (
        <GoogleLinkForm
          linkPrompt={linkPrompt}
          rememberMe={true}
          onSuccess={(data) => {
            if (onLoginSuccess) {
              onLoginSuccess(data?.user?.role === "admin" ? "admin" : "overview");
            }
          }}
          onCancel={() => {
            setError(null);
            setLinkPrompt(null);
            setAuthStep("choose");
          }}
          onError={(msg) => setError(msg)}
        />
      ) : (
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "13px" }}>
          <button
            type="button"
            onClick={() => {
              setError(null);
              setAuthStep("choose");
            }}
            style={{
              alignSelf: "flex-start",
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              background: "none",
              border: "none",
              color: "var(--muted)",
              fontSize: "12px",
              fontWeight: 600,
              cursor: "pointer",
              padding: 0,
            }}
          >
            <ArrowLeft size={14} />
            <span>All sign-up options</span>
          </button>

          <div>
            <label htmlFor="reg-fullname" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "5px" }}>
              Full Name *
            </label>
            <div style={{ position: "relative" }}>
              <BadgeCheck size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
              <input
                id="reg-fullname"
                type="text"
                placeholder="Jane Doe"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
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

          <div>
            <label htmlFor="reg-username" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "5px" }}>
              Username *
            </label>
            <div style={{ position: "relative" }}>
              <User size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
              <input
                id="reg-username"
                type="text"
                placeholder="janedoe"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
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

          <div>
            <label htmlFor="reg-email" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "5px" }}>
              Email Address *
            </label>
            <div style={{ position: "relative" }}>
              <Mail size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
              <input
                id="reg-email"
                type="email"
                placeholder="name@example.com"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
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

          <div>
            <label htmlFor="reg-password" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "5px" }}>
              Password *
            </label>
            <div style={{ position: "relative" }}>
              <Lock size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
              <input
                id="reg-password"
                type={showPassword ? "text" : "password"}
                placeholder="Create a strong password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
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
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                style={{ position: "absolute", right: "10px", top: "50%", transform: "translateY(-50%)", background: "none", border: "none", color: "var(--muted)", cursor: "pointer", padding: "4px", display: "grid", placeItems: "center" }}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>

            <ul style={{ margin: "8px 0 0", padding: 0, listStyle: "none", display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 8px" }}>
              {PASSWORD_REQUIREMENTS.map((rule) => {
                const met = rule.test(password);
                return (
                  <li
                    key={rule.label}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "5px",
                      fontSize: "11px",
                      color: met ? "#10b981" : "var(--muted)",
                    }}
                  >
                    <Check size={11} strokeWidth={2.8} style={{ opacity: met ? 1 : 0.4, flexShrink: 0 }} />
                    <span>{rule.label}</span>
                  </li>
                );
              })}
            </ul>
          </div>

          <div>
            <label htmlFor="reg-confirm" style={{ display: "block", fontSize: "12.5px", fontWeight: 600, color: "var(--text)", marginBottom: "5px" }}>
              Confirm Password *
            </label>
            <div style={{ position: "relative" }}>
              <Lock size={16} style={{ position: "absolute", left: "13px", top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }} />
              <input
                id="reg-confirm"
                type={showConfirmPassword ? "text" : "password"}
                placeholder="Re-enter your password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                style={{
                  width: "100%",
                  padding: "10px 42px 10px 38px",
                  borderRadius: "9px",
                  border: `1px solid ${confirmPassword && confirmPassword !== password ? "rgba(239, 68, 68, 0.5)" : "var(--border)"}`,
                  background: "var(--panel-soft)",
                  color: "var(--text)",
                  fontSize: "13.5px",
                  outline: "none",
                  boxSizing: "border-box",
                }}
              />
              <button
                type="button"
                onClick={() => setShowConfirmPassword((v) => !v)}
                aria-label={showConfirmPassword ? "Hide confirm password" : "Show confirm password"}
                style={{ position: "absolute", right: "10px", top: "50%", transform: "translateY(-50%)", background: "none", border: "none", color: "var(--muted)", cursor: "pointer", padding: "4px", display: "grid", placeItems: "center" }}
              >
                {showConfirmPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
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
              marginTop: "4px",
              boxShadow: "0 2px 8px rgba(37, 99, 235, 0.24)",
            }}
          >
            <span>{loading ? "Creating account..." : "Create Account"}</span>
            <ArrowRight size={16} />
          </button>
        </form>
      )}
    </AuthCardShell>
  );
}
