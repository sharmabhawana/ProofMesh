import { useState } from "react";
import apiClient from "../services/api";
import {
  User,
  Globe,
  Sun,
  Moon,
  Trash2,
  LogOut,
  ShieldCheck,
  KeyRound,
  Link2Off,
  CheckCircle2,
  AlertCircle,
  Eye,
  EyeOff,
} from "lucide-react";
import { useAuth } from "../context/useAuth";
import { useTheme } from "../context/useTheme";
import { API_BASE_URL } from "../services/api";
import GoogleSignInButton from "../components/GoogleSignInButton";
import SystemHealth from "./SystemHealth";

function providerLabel(authProvider) {
  if (authProvider === "google_and_email") return "Google & Email Password";
  if (authProvider === "google") return "Google Sign-In Only";
  return "Email & Password";
}

export default function Settings({
  activeTab = "account",
  onTabChange,
  healthData = null,
  workflowData = null,
  integrityData = null,
  onRefreshHealth = null,
}) {
  const {
    user,
    logout,
    logoutAll,
    unlinkGoogle,
    setAccountPassword,
    changeAccountPassword,
  } = useAuth();
  const { theme, setTheme } = useTheme();
  const [cacheCleared, setCacheCleared] = useState(false);
  const [localTab, setLocalTab] = useState(activeTab || "account");
  const currentTab = onTabChange ? activeTab : localTab;
  const selectTab = (nextTab) => {
    setLocalTab(nextTab);
    if (onTabChange) onTabChange(nextTab);
  };

  const [secMessage, setSecMessage] = useState(null);
  const [secError, setSecError] = useState(null);
  const [secBusy, setSecBusy] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);

  const hasPassword = Boolean(user?.has_password ?? true);
  const googleLinked = Boolean(user?.google_linked);

  const handleClearCache = () => {
    // Preserve active session credentials and theme preference, purge cached UI data
    const token = localStorage.getItem("proofmesh_token") || sessionStorage.getItem("proofmesh_token");
    const storedUser = localStorage.getItem("proofmesh_user") || sessionStorage.getItem("proofmesh_user");
    const wasRemembered = Boolean(localStorage.getItem("proofmesh_token"));
    const storedTheme = localStorage.getItem("proofmesh-theme");

    localStorage.clear();
    sessionStorage.clear();

    if (token) {
      const storage = wasRemembered ? localStorage : sessionStorage;
      storage.setItem("proofmesh_token", token);
      if (storedUser) storage.setItem("proofmesh_user", storedUser);
    }
    if (storedTheme) localStorage.setItem("proofmesh-theme", storedTheme);

    setCacheCleared(true);
    setTimeout(() => setCacheCleared(false), 3000);
  };

  const handlePasswordSubmit = async (e) => {
    e.preventDefault();
    setSecMessage(null);
    setSecError(null);

    if (newPassword !== confirmPassword) {
      setSecError("Passwords do not match.");
      return;
    }

    setSecBusy(true);
    try {
      const res = hasPassword
        ? await changeAccountPassword(currentPassword, newPassword, confirmPassword)
        : await setAccountPassword(newPassword, confirmPassword);
      setSecMessage(res?.message || "Password updated successfully.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setSecError(typeof detail === "string" ? detail : "Unable to update password.");
    } finally {
      setSecBusy(false);
    }
  };

  const handleUnlinkGoogle = async () => {
    setSecMessage(null);
    setSecError(null);
    setSecBusy(true);
    try {
      const res = await unlinkGoogle();
      setSecMessage(res?.message || "Google account unlinked.");
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setSecError(typeof detail === "string" ? detail : "Unable to unlink Google account.");
    } finally {
      setSecBusy(false);
    }
  };

  return (
    <div
      className="page-container"
      style={{ display: "flex", flexDirection: "column", gap: "24px", maxWidth: "920px" }}
    >
      <div
        role="tablist"
        aria-label="Settings and diagnostics tabs"
        style={{
          display: "flex",
          gap: "8px",
          flexWrap: "wrap",
          padding: "6px",
          borderRadius: "12px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
        }}
      >
        {[
          { id: "account", label: "Account & Security" },
          { id: "health", label: "System & Database Diagnostics" },
        ].map((t) => {
          const active = currentTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => selectTab(t.id)}
              style={{
                padding: "8px 14px",
                borderRadius: "8px",
                border: active ? "1px solid rgba(37, 99, 235, 0.35)" : "1px solid transparent",
                background: active ? "var(--accent-soft)" : "transparent",
                color: active ? "var(--accent)" : "var(--muted)",
                fontSize: "13px",
                fontWeight: active ? 700 : 600,
                cursor: "pointer",
              }}
            >
              {t.label}
            </button>
          );
        })}
      </div>

      {currentTab === "health" ? (
        <SystemHealth
          healthData={healthData}
          workflowData={workflowData}
          integrityData={integrityData}
          onRefresh={onRefreshHealth}
        />
      ) : (
        <>
      {/* Header */}
      <div
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
        }}
      >
        <div className="eyebrow">SYSTEM CONFIGURATION</div>
        <h2 style={{ fontSize: "22px", fontWeight: 750, color: "var(--text)", margin: "4px 0" }}>
          Platform Settings & User Profile
        </h2>
        <p style={{ color: "var(--muted)", fontSize: "13px", margin: 0 }}>
          Manage your authenticated identity, customize interface preferences, and view API connection endpoints.
        </p>
      </div>

      {/* User Identity Card */}
      <article
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <User size={20} style={{ color: "var(--accent)" }} />
          <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
            Authenticated Operator Profile
          </h3>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
            gap: "16px",
            background: "var(--panel-soft)",
            padding: "16px",
            borderRadius: "10px",
            border: "1px solid var(--border)",
          }}
        >
          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Full Name
            </div>
            <strong style={{ fontSize: "14px", color: "var(--text)" }}>
              {user?.full_name || user?.username || "Operator"}
            </strong>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Username
            </div>
            <strong style={{ fontSize: "14px", color: "var(--text)" }}>
              {user?.username || "Anonymous"}
            </strong>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Email Address
            </div>
            <strong style={{ fontSize: "14px", color: "var(--text)" }}>
              {user?.email || "Not provided"}
            </strong>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Access Role
            </div>
            <span
              style={{
                display: "inline-block",
                fontSize: "11px",
                fontWeight: 700,
                textTransform: "uppercase",
                padding: "2px 8px",
                borderRadius: "4px",
                background: "var(--accent-soft)",
                color: "var(--accent)",
                marginTop: "2px",
              }}
            >
              {user?.role || "Operator"}
            </span>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Account State
            </div>
            <strong style={{ fontSize: "14px", color: user?.is_active ? "#10b981" : "#ef4444" }}>
              {user?.is_active ? "Active & Authorized" : "Disabled"}
            </strong>
          </div>
        </div>
      </article>

      {/* Account Security & Connected Authentication Providers */}
      <article
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <ShieldCheck size={20} style={{ color: "var(--accent)" }} />
          <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
            Account Security &amp; Connected Providers
          </h3>
        </div>

        {secError && (
          <div
            role="alert"
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: "10px",
              padding: "11px 13px",
              borderRadius: "9px",
              background: "rgba(239, 68, 68, 0.1)",
              border: "1px solid rgba(239, 68, 68, 0.25)",
              color: "#ef4444",
              fontSize: "13px",
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{secError}</span>
          </div>
        )}

        {secMessage && (
          <div
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: "10px",
              padding: "11px 13px",
              borderRadius: "9px",
              background: "rgba(16, 185, 129, 0.1)",
              border: "1px solid rgba(16, 185, 129, 0.25)",
              color: "#10b981",
              fontSize: "13px",
            }}
          >
            <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{secMessage}</span>
          </div>
        )}

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
            gap: "14px",
            background: "var(--panel-soft)",
            padding: "16px",
            borderRadius: "10px",
            border: "1px solid var(--border)",
          }}
        >
          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Sign-In Method
            </div>
            <strong style={{ fontSize: "13.5px", color: "var(--text)" }}>
              {providerLabel(user?.auth_provider)}
            </strong>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Google Account
            </div>
            <strong style={{ fontSize: "13.5px", color: googleLinked ? "#10b981" : "var(--muted)" }}>
              {googleLinked ? "Connected" : "Not Connected"}
            </strong>
          </div>

          <div>
            <div style={{ fontSize: "11px", color: "var(--muted)", textTransform: "uppercase" }}>
              Password Status
            </div>
            <strong style={{ fontSize: "13.5px", color: hasPassword ? "#10b981" : "#f59e0b" }}>
              {hasPassword ? "Password Configured" : "Not Set (Google-Only)"}
            </strong>
          </div>
        </div>

        {/* Connect or Disconnect Google Sign-In */}
        <div
          style={{
            padding: "16px",
            borderRadius: "10px",
            border: "1px solid var(--border)",
            background: "var(--panel-soft)",
            display: "flex",
            flexDirection: "column",
            gap: "12px",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            <div>
              <strong style={{ fontSize: "14px", color: "var(--text)" }}>Google Authentication</strong>
              <p style={{ margin: "3px 0 0", fontSize: "12.5px", color: "var(--muted)" }}>
                {googleLinked
                  ? "Your ProofMesh account is bound to a verified Google identity."
                  : "Connect a Google account for passwordless sign-in while preserving your workspace."}
              </p>
            </div>
            {googleLinked && (
              <button
                type="button"
                className="button button-secondary"
                onClick={handleUnlinkGoogle}
                disabled={secBusy || !hasPassword}
                title={
                  hasPassword
                    ? "Disconnect Google Sign-In"
                    : "Set a ProofMesh password before disconnecting Google"
                }
                style={{ height: "38px" }}
              >
                <Link2Off size={15} />
                <span>Disconnect Google</span>
              </button>
            )}
          </div>

          {!googleLinked && (
            <div style={{ maxWidth: "320px" }}>
              <GoogleSignInButton
                mode="link"
                label="Connect Google Account"
                onSuccess={(res) => {
                  setSecError(null);
                  setSecMessage(res?.message || "Google account connected.");
                }}
                onError={(msg) => setSecError(msg)}
              />
            </div>
          )}

          {googleLinked && !hasPassword && (
            <p style={{ margin: 0, fontSize: "12px", color: "var(--muted)" }}>
              Create a ProofMesh password below before disconnecting Google so your account always keeps at least one active login method.
            </p>
          )}
        </div>

        {/* Create or Change Password */}
        <form
          onSubmit={handlePasswordSubmit}
          style={{
            padding: "16px",
            borderRadius: "10px",
            border: "1px solid var(--border)",
            background: "var(--panel-soft)",
            display: "flex",
            flexDirection: "column",
            gap: "12px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <KeyRound size={16} style={{ color: "var(--accent)" }} />
              <strong style={{ fontSize: "14px", color: "var(--text)" }}>
                {hasPassword ? "Change Password" : "Set a ProofMesh Password"}
              </strong>
            </div>
            <button
              type="button"
              onClick={() => setShowPasswords((v) => !v)}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "5px",
                background: "none",
                border: "none",
                color: "var(--muted)",
                fontSize: "12px",
                cursor: "pointer",
              }}
            >
              {showPasswords ? <EyeOff size={14} /> : <Eye size={14} />}
              <span>{showPasswords ? "Hide" : "Show"}</span>
            </button>
          </div>

          <p style={{ margin: 0, fontSize: "12.5px", color: "var(--muted)" }}>
            {hasPassword
              ? "Updating your password will invalidate older active sessions."
              : "Add an email password as an optional sign-in method alongside Google."}
          </p>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "12px" }}>
            {hasPassword && (
              <div>
                <label htmlFor="sec-cur-pass" style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "5px", color: "var(--text)" }}>
                  Current Password
                </label>
                <input
                  id="sec-cur-pass"
                  type={showPasswords ? "text" : "password"}
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                  style={{
                    width: "100%",
                    padding: "9px 12px",
                    borderRadius: "8px",
                    border: "1px solid var(--border)",
                    background: "var(--panel)",
                    color: "var(--text)",
                    fontSize: "13px",
                    boxSizing: "border-box",
                  }}
                />
              </div>
            )}

            <div>
              <label htmlFor="sec-new-pass" style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "5px", color: "var(--text)" }}>
                New Password
              </label>
              <input
                id="sec-new-pass"
                type={showPasswords ? "text" : "password"}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                placeholder="Min 8 chars, upper, lower, number, symbol"
                style={{
                  width: "100%",
                  padding: "9px 12px",
                  borderRadius: "8px",
                  border: "1px solid var(--border)",
                  background: "var(--panel)",
                  color: "var(--text)",
                  fontSize: "13px",
                  boxSizing: "border-box",
                }}
              />
            </div>

            <div>
              <label htmlFor="sec-conf-pass" style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "5px", color: "var(--text)" }}>
                Confirm Password
              </label>
              <input
                id="sec-conf-pass"
                type={showPasswords ? "text" : "password"}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                style={{
                  width: "100%",
                  padding: "9px 12px",
                  borderRadius: "8px",
                  border: "1px solid var(--border)",
                  background: "var(--panel)",
                  color: "var(--text)",
                  fontSize: "13px",
                  boxSizing: "border-box",
                }}
              />
            </div>
          </div>

          <div>
            <button
              type="submit"
              className="button"
              disabled={secBusy}
              style={{ height: "38px" }}
            >
              <span>{secBusy ? "Saving..." : hasPassword ? "Update Password" : "Create Password"}</span>
            </button>
          </div>
        </form>
      </article>

      {/* API & Security Details (Admin Only) */}
      {user?.role === "admin" && (
      <article
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <Globe size={20} style={{ color: "var(--accent)" }} />
          <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
            Backend API Target
          </h3>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              padding: "10px 0",
              borderBottom: "1px solid var(--border)",
              fontSize: "13px",
            }}
          >
            <span style={{ color: "var(--muted)" }}>Base URL:</span>
            <strong style={{ color: "var(--accent)", fontFamily: "monospace" }}>
              {API_BASE_URL}
            </strong>
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              padding: "10px 0",
              borderBottom: "1px solid var(--border)",
              fontSize: "13px",
            }}
          >
            <span style={{ color: "var(--muted)" }}>Authentication Scheme:</span>
            <strong style={{ color: "var(--text)" }}>OAuth2 Bearer Token (JWT / HS256)</strong>
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              padding: "10px 0",
              borderBottom: "1px solid var(--border)",
              fontSize: "13px",
            }}
          >
            <span style={{ color: "var(--muted)" }}>Token Expiration:</span>
            <strong style={{ color: "var(--text)" }}>60 Minutes Sliding Window</strong>
          </div>
        </div>
      </article>
      )}

      {/* Interface & Theme Preferences */}
      <article
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
          Interface Theme & Appearance
        </h3>

        <div style={{ display: "flex", gap: "16px" }}>
          <button
            onClick={() => setTheme("dark")}
            style={{
              flex: 1,
              padding: "14px",
              borderRadius: "10px",
              border: `2px solid ${theme === "dark" ? "var(--accent)" : "var(--border)"}`,
              background: "var(--panel-soft)",
              color: "var(--text)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "10px",
              fontWeight: 650,
              fontSize: "13px",
              cursor: "pointer",
            }}
          >
            <Moon size={18} />
            <span>Dark Navy (Enterprise)</span>
          </button>

          <button
            onClick={() => setTheme("light")}
            style={{
              flex: 1,
              padding: "14px",
              borderRadius: "10px",
              border: `2px solid ${theme === "light" ? "var(--accent)" : "var(--border)"}`,
              background: "var(--panel-soft)",
              color: "var(--text)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: "10px",
              fontWeight: 650,
              fontSize: "13px",
              cursor: "pointer",
            }}
          >
            <Sun size={18} />
            <span>Light Interface</span>
          </button>
        </div>
      </article>

      {/* Session Management & Danger Zone */}
      <article
        className="panel"
        style={{
          background: "var(--panel)",
          border: "1px solid var(--border)",
          borderRadius: "14px",
          padding: "24px",
          display: "flex",
          flexDirection: "column",
          gap: "18px",
        }}
      >
        <h3 style={{ fontSize: "16px", fontWeight: 700, margin: 0, color: "var(--text)" }}>
          Session & Data Actions
        </h3>

        <div style={{ display: "flex", gap: "14px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="button button-secondary"
            onClick={handleClearCache}
            style={{ height: "38px" }}
          >
            <Trash2 size={16} />
            <span>{cacheCleared ? "Cache Cleared!" : "Clear Local Storage Cache"}</span>
          </button>

          <button
            type="button"
            className="button button-danger"
            onClick={logout}
            style={{ height: "38px" }}
          >
            <LogOut size={16} />
            <span>End Session &amp; Sign Out</span>
          </button>

          <button
            type="button"
            className="button button-secondary"
            onClick={logoutAll}
            style={{ height: "38px" }}
          >
            <LogOut size={16} />
            <span>Sign Out All Sessions</span>
          </button>
        </div>
      </article>

      <DeleteAccountCard hasPassword={Boolean(user?.has_password)} onDeleted={logout} />
        </>
      )}
    </div>
  );
}

function DeleteAccountCard({ hasPassword, onDeleted }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleDelete = async (e) => {
    e.preventDefault();
    setError(null);
    if (confirmText.trim().toUpperCase() !== "DELETE") {
      setError("Please type DELETE to confirm permanent account deletion.");
      return;
    }
    setBusy(true);
    try {
      await apiClient.delete("/api/auth/account", {
        data: {
          password: hasPassword ? password : null,
          confirmation: confirmText.trim(),
        },
      });
      onDeleted();
    } catch (err) {
      setError(err?.response?.data?.detail || "Unable to delete account. Please verify your credentials.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="panel" style={{ borderColor: "rgba(239, 68, 68, 0.35)" }}>
      <header className="panel-header">
        <div>
          <span className="eyebrow" style={{ color: "#ef4444" }}>Danger Zone</span>
          <h2>Delete Account</h2>
        </div>
      </header>
      <p style={{ fontSize: "13px", color: "var(--muted)", marginTop: 0 }}>
        Permanently delete your ProofMesh account and associated profile credentials. This action cannot be undone.
      </p>
      {!open ? (
        <button
          type="button"
          className="button button-danger"
          onClick={() => setOpen(true)}
          style={{ height: "38px" }}
        >
          <Trash2 size={16} />
          <span>Delete Account</span>
        </button>
      ) : (
        <form onSubmit={handleDelete} style={{ display: "grid", gap: "12px", maxWidth: "420px" }}>
          {error && (
            <div style={{ padding: "10px 12px", borderRadius: "8px", background: "rgba(239,68,68,0.1)", color: "#ef4444", fontSize: "12.5px" }}>
              {error}
            </div>
          )}
          {hasPassword && (
            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "4px" }}>
                Current Password *
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                placeholder="Enter your password"
                style={{ width: "100%", padding: "9px 12px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)" }}
              />
            </div>
          )}
          <div>
            <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "4px" }}>
              Type DELETE to confirm *
            </label>
            <input
              type="text"
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              required
              placeholder="DELETE"
              style={{ width: "100%", padding: "9px 12px", borderRadius: "8px", border: "1px solid var(--border)", background: "var(--panel-soft)", color: "var(--text)" }}
            />
          </div>
          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
            <button type="submit" className="button button-danger" disabled={busy}>
              <Trash2 size={15} />
              <span>{busy ? "Deleting..." : "Confirm Permanent Deletion"}</span>
            </button>
            <button type="button" className="button button-secondary" onClick={() => { setOpen(false); setError(null); }}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </article>
  );
}

