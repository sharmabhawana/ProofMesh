import api from "./api";

export const authService = {
  /**
   * Log in user or authorized owner through unified authentication endpoint
   * @param {string} email - user's email address or username
   * @param {string} password - plain password
   * @param {string} [portal="unified"] - optional explicit portal override
   */
  async login(email, password, portal = "unified", rememberMe = false) {
    const params = new URLSearchParams();
    params.append("username", email.trim());
    params.append("password", password);
    params.append("remember_me", rememberMe ? "true" : "false");
    if (portal === "admin" || portal === "user") {
      params.append("scope", portal);
    }

    const endpoint =
      portal === "admin"
        ? "/api/auth/admin/login"
        : portal === "user"
        ? "/api/auth/user/login"
        : "/api/auth/login";
    const response = await api.post(endpoint, params, {
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
    });

    const { access_token, user } = response.data;
    if (access_token) {
      this._persistSession(access_token, user, rememberMe);
    }
    return response.data;
  },

  _persistSession(accessToken, user, rememberMe = false) {
    localStorage.removeItem("proofmesh_token");
    localStorage.removeItem("proofmesh_user");
    sessionStorage.removeItem("proofmesh_token");
    sessionStorage.removeItem("proofmesh_user");
    const target = rememberMe ? localStorage : sessionStorage;
    target.setItem("proofmesh_token", accessToken);
    if (user) {
      target.setItem("proofmesh_user", JSON.stringify(user));
    }
  },

  /**
   * Register a new user account
   * @param {string} username
   * @param {string} email
   * @param {string} password
   * @param {string} [fullName]
   */
  async register(username, email, password, fullName = null) {
    const response = await api.post("/api/auth/register", {
      username: username.trim(),
      email: email.trim().toLowerCase(),
      password,
      full_name: fullName ? fullName.trim() : null,
    });
    return response.data;
  },

  /**
   * Fetch current user profile with token
   */
  async getProfile() {
    const response = await api.get("/api/auth/me");
    if (response.data) {
      const target = localStorage.getItem("proofmesh_token") ? localStorage : sessionStorage;
      target.setItem("proofmesh_user", JSON.stringify(response.data));
    }
    return response.data;
  },

  /**
   * Logout user, notify backend to revoke token, and purge local + session credentials
   */
  async logout() {
    try {
      if (this.getToken()) {
        await api.post("/api/auth/logout");
      }
    } catch {
      // Ignore network errors during logout to guarantee client session cleanup
    } finally {
      localStorage.removeItem("proofmesh_token");
      localStorage.removeItem("proofmesh_user");
      sessionStorage.removeItem("proofmesh_token");
      sessionStorage.removeItem("proofmesh_user");
      window.dispatchEvent(new CustomEvent("proofmesh-auth-change"));
    }
  },

  getToken() {
    return (
      localStorage.getItem("proofmesh_token") ||
      sessionStorage.getItem("proofmesh_token")
    );
  },

  getUser() {
    const raw =
      localStorage.getItem("proofmesh_user") ||
      sessionStorage.getItem("proofmesh_user");
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  },

  isAuthenticated() {
    return !!this.getToken();
  },

  /**
   * Request a password-reset link for the given email.
   * Always resolves successfully (generic response – no enumeration).
   * @param {string} email
   */
  async forgotPassword(email) {
    const response = await api.post("/api/auth/forgot-password", {
      email: email.trim().toLowerCase(),
    });
    return response.data;
  },

  /**
   * Reset the user's password using a single-use token from the reset email.
   * @param {string} token  - raw token from URL query string
   * @param {string} newPassword
   */
  async resetPassword(token, newPassword) {
    const response = await api.post("/api/auth/reset-password", {
      token,
      new_password: newPassword,
    });
    return response.data;
  },

  async getOAuthConfig() {
    const response = await api.get("/api/auth/oauth/config");
    return response.data;
  },

  async googleLogin(tokenOrPayload, portal = "unified", rememberMe = true, linkPassword = null) {
    const payload = {
      portal,
      remember_me: rememberMe,
    };
    if (typeof tokenOrPayload === "string") {
      payload.credential = tokenOrPayload;
    } else if (tokenOrPayload && typeof tokenOrPayload === "object") {
      if (tokenOrPayload.credential) payload.credential = tokenOrPayload.credential;
      if (tokenOrPayload.access_token) payload.access_token = tokenOrPayload.access_token;
    }
    if (linkPassword) {
      payload.link_password = linkPassword;
    }
    const response = await api.post("/api/auth/google", payload);
    const { access_token, user } = response.data;
    if (access_token) {
      this._persistSession(access_token, user, rememberMe);
    }
    return response.data;
  },

  async linkGoogle(tokenOrPayload) {
    const payload = {};
    if (typeof tokenOrPayload === "string") {
      payload.credential = tokenOrPayload;
    } else if (tokenOrPayload && typeof tokenOrPayload === "object") {
      if (tokenOrPayload.credential) payload.credential = tokenOrPayload.credential;
      if (tokenOrPayload.access_token) payload.access_token = tokenOrPayload.access_token;
    }
    const response = await api.post("/api/auth/me/link-google", payload);
    if (response.data?.user) {
      const target = localStorage.getItem("proofmesh_token") ? localStorage : sessionStorage;
      target.setItem("proofmesh_user", JSON.stringify(response.data.user));
    }
    return response.data;
  },

  async unlinkGoogle() {
    const response = await api.post("/api/auth/me/unlink-google");
    if (response.data?.user) {
      const target = localStorage.getItem("proofmesh_token") ? localStorage : sessionStorage;
      target.setItem("proofmesh_user", JSON.stringify(response.data.user));
    }
    return response.data;
  },

  async setPassword(newPassword, confirmPassword) {
    const response = await api.post("/api/auth/me/set-password", {
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
    if (response.data?.user) {
      const target = localStorage.getItem("proofmesh_token") ? localStorage : sessionStorage;
      target.setItem("proofmesh_user", JSON.stringify(response.data.user));
    }
    return response.data;
  },

  async changePassword(currentPassword, newPassword, confirmPassword) {
    const response = await api.post("/api/auth/me/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
    if (response.data?.access_token) {
      const rememberMe = Boolean(localStorage.getItem("proofmesh_token"));
      this._persistSession(response.data.access_token, response.data.user, rememberMe);
    } else if (response.data?.user) {
      const target = localStorage.getItem("proofmesh_token") ? localStorage : sessionStorage;
      target.setItem("proofmesh_user", JSON.stringify(response.data.user));
    }
    return response.data;
  },

  async logoutAll() {
    try {
      if (this.getToken()) {
        await api.post("/api/auth/logout-all");
      }
    } finally {
      localStorage.removeItem("proofmesh_token");
      localStorage.removeItem("proofmesh_user");
      sessionStorage.removeItem("proofmesh_token");
      sessionStorage.removeItem("proofmesh_user");
      window.dispatchEvent(new CustomEvent("proofmesh-auth-change"));
    }
  },

  /**
   * Request an administrator password-reset link (verified admin account only).
   * @param {string} email
   */
  async adminForgotPassword(email) {
    const response = await api.post("/api/auth/admin/forgot-password", {
      email: email.trim().toLowerCase(),
    });
    return response.data;
  },

  /**
   * Reset the administrator password using an admin-scoped token.
   * @param {string} token
   * @param {string} newPassword
   */
  async adminResetPassword(token, newPassword) {
    const response = await api.post("/api/auth/admin/reset-password", {
      token,
      new_password: newPassword,
    });
    return response.data;
  },
};

export default authService;

