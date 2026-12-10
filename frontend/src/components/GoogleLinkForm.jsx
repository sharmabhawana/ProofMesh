import { useState } from "react";
import { ArrowLeft, Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/useAuth";

export default function GoogleLinkForm({
  linkPrompt,
  rememberMe = true,
  onSuccess,
  onCancel,
  onError,
}) {
  const { googleLogin } = useAuth();
  const [linkPassword, setLinkPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleLinkSubmit = async (e) => {
    e.preventDefault();
    if (!linkPassword) {
      if (onError) onError("Please enter your existing ProofMesh password to link Google Sign-In.");
      return;
    }
    setSubmitting(true);
    if (onError) onError(null);
    try {
      const tokenPayload = linkPrompt.access_token
        ? { access_token: linkPrompt.access_token }
        : { credential: linkPrompt.credential };
      const data = await googleLogin(
        tokenPayload,
        "unified",
        rememberMe,
        linkPassword
      );
      if (onSuccess) onSuccess(data);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      const msg =
        (typeof detail === "string" ? detail : detail?.message) ||
        "Could not verify your password to link Google Sign-In.";
      if (onError) onError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleLinkSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      <button
        type="button"
        onClick={onCancel}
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
        <span>Back to sign-in options</span>
      </button>

      <div
        style={{
          padding: "12px 14px",
          borderRadius: "9px",
          background: "rgba(37, 99, 235, 0.08)",
          border: "1px solid rgba(37, 99, 235, 0.22)",
          display: "flex",
          alignItems: "flex-start",
          gap: "10px",
        }}
      >
        <ShieldCheck size={18} style={{ color: "#2563eb", flexShrink: 0, marginTop: "2px" }} />
        <div style={{ fontSize: "12.5px", lineHeight: 1.5, color: "var(--text)" }}>
          <strong>Verify account ownership</strong>
          <div style={{ color: "var(--muted)", marginTop: "2px" }}>
            {linkPrompt.message ||
              `An existing account uses ${linkPrompt.email}. Enter your ProofMesh password once to link Google Sign-In.`}
          </div>
        </div>
      </div>

      <div>
        <label
          htmlFor="link-google-password"
          style={{
            display: "block",
            fontSize: "12.5px",
            fontWeight: 600,
            color: "var(--text)",
            marginBottom: "6px",
          }}
        >
          ProofMesh Password for {linkPrompt.email}
        </label>
        <div style={{ position: "relative" }}>
          <Lock
            size={15}
            style={{
              position: "absolute",
              left: "12px",
              top: "50%",
              transform: "translateY(-50%)",
              color: "var(--muted)",
              pointerEvents: "none",
            }}
          />
          <input
            id="link-google-password"
            type={showPassword ? "text" : "password"}
            value={linkPassword}
            onChange={(e) => setLinkPassword(e.target.value)}
            placeholder="Enter your existing password"
            autoComplete="current-password"
            style={{
              width: "100%",
              height: "42px",
              padding: "0 40px 0 36px",
              borderRadius: "9px",
              border: "1px solid var(--border)",
              background: "var(--panel-soft)",
              color: "var(--text)",
              fontSize: "13.5px",
              boxSizing: "border-box",
            }}
          />
          <button
            type="button"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? "Hide password" : "Show password"}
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
            }}
          >
            {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
          </button>
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting}
        style={{
          width: "100%",
          height: "44px",
          borderRadius: "9px",
          border: "none",
          background: "#2563eb",
          color: "#ffffff",
          fontSize: "13.5px",
          fontWeight: 650,
          cursor: submitting ? "wait" : "pointer",
          opacity: submitting ? 0.78 : 1,
        }}
      >
        {submitting ? "Verifying & Linking…" : "Confirm Password & Link Google"}
      </button>
    </form>
  );
}
