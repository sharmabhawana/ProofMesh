import { useState } from "react";
import {
  Lock,
  Mail,
  User,
  Eye,
  EyeOff,
  AlertCircle,
  ArrowLeft,
  ArrowRight,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import AuthCardShell from "../components/AuthCardShell";
import GoogleSignInButton from "../components/GoogleSignInButton";
import GoogleLinkForm from "../components/GoogleLinkForm";

export default function Login({
  onSwitchToRegister,
  onLoginSuccess,
  onForgotPassword,
  onBackHome,
}) {
  const { login } = useAuth();
  const [authStep, setAuthStep] = useState("choose"); // "choose" | "email" | "link"
  const [linkPrompt, setLinkPrompt] = useState(null);
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanIdentifier = identifier.trim();

    if (!cleanIdentifier || !password) {
      setError("Please provide your email address or username and password.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await login(cleanIdentifier, password, "unified", rememberMe);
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
          "Unable to reach the ProofMesh authentication server. Please try again."
        );
      } else {
        setError("Incorrect email/username or password. Please verify your credentials.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCardShell
      onBackHome={onBackHome}
      title="Welcome back to ProofMesh"
      subtitle="Sign in to access your AI provenance and trust workspace."
      footer={
        <>
          Don&apos;t have an account?{" "}
          <button
            type="button"
            onClick={onSwitchToRegister}
            style={{
              background: "none",
              border: "none",
              color: "#2563eb",
              fontWeight: 650,
              cursor: "pointer",
              padding: 0,
            }}
          >
            Create an account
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

      {authStep === "choose" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          <GoogleSignInButton
            portal="unified"
            rememberMe={rememberMe}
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

          {/* OR Divider */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "12px",
              margin: "2px 0",
            }}
          >
            <div style={{ flex: 1, height: "1px", background: "var(--border)" }} />
            <span
              style={{
                fontSize: "11.5px",
                fontWeight: 650,
                color: "var(--muted)",
                letterSpacing: "0.06em",
              }}
            >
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
            <span>Continue with Email</span>
          </button>
        </div>
      ) : authStep === "link" && linkPrompt ? (
        <GoogleLinkForm
          linkPrompt={linkPrompt}
          rememberMe={rememberMe}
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
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "15px" }}>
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
            <span>All sign-in options</span>
          </button>

          <div>
            <label
              htmlFor="login-identifier"
              style={{
                display: "block",
                fontSize: "12.5px",
                fontWeight: 600,
                color: "var(--text)",
                marginBottom: "6px",
              }}
            >
              Email address or username
            </label>
            <div style={{ position: "relative" }}>
              <User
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
                id="login-identifier"
                type="text"
                placeholder="name@example.com or username"
                autoComplete="username"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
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
            <label
              htmlFor="login-password"
              style={{
                display: "block",
                fontSize: "12.5px",
                fontWeight: 600,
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
                  left: "13px",
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "var(--muted)",
                }}
              />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                placeholder="Enter your password"
                autoComplete="current-password"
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
                style={{
                  position: "absolute",
                  right: "10px",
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

          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "10px",
              flexWrap: "wrap",
            }}
          >
            <label
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                fontSize: "12.5px",
                color: "var(--text)",
                cursor: "pointer",
                userSelect: "none",
              }}
            >
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                style={{ width: "15px", height: "15px", accentColor: "#2563eb", cursor: "pointer" }}
              />
              <span>Remember me</span>
            </label>

            {onForgotPassword && (
              <button
                type="button"
                onClick={() => onForgotPassword("user")}
                style={{
                  background: "none",
                  border: "none",
                  color: "#2563eb",
                  fontSize: "12.5px",
                  cursor: "pointer",
                  padding: 0,
                  fontWeight: 600,
                }}
              >
                Forgot password?
              </button>
            )}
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
              marginTop: "2px",
              boxShadow: "0 2px 8px rgba(37, 99, 235, 0.24)",
            }}
          >
            <span>{loading ? "Signing in..." : "Sign In"}</span>
            <ArrowRight size={16} />
          </button>
        </form>
      )}
    </AuthCardShell>
  );
}
