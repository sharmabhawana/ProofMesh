import { useEffect, useState, useCallback } from "react";
import authService from "../services/authService";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => authService.getToken());
  const [user, setUser] = useState(() => authService.getUser());
  const [loading, setLoading] = useState(() => Boolean(authService.getToken()));

  // Initialize and check current user with backend if token exists
  const checkAuth = useCallback(async () => {
    const savedToken = authService.getToken();
    if (savedToken) {
      try {
        const profile = await authService.getProfile();
        setUser(profile);
        setToken(savedToken);
      } catch (err) {
        console.warn("Session check failed or token expired:", err?.response?.data?.detail || err.message);
        authService.logout();
        setToken(null);
        setUser(null);
      }
    } else {
      setToken(null);
      setUser(null);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    let active = true;
    const savedToken = authService.getToken();
    if (savedToken) {
      authService
        .getProfile()
        .then((profile) => {
          if (!active) return;
          setUser(profile);
          setToken(savedToken);
        })
        .catch((err) => {
          if (!active) return;
          console.warn("Session check failed or token expired:", err?.response?.data?.detail || err.message);
          authService.logout();
          setToken(null);
          setUser(null);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }

    const handleAuthExpired = () => {
      setToken(null);
      setUser(null);
    };

    window.addEventListener("proofmesh-auth-expired", handleAuthExpired);
    window.addEventListener("proofmesh-auth-change", checkAuth);

    return () => {
      active = false;
      window.removeEventListener("proofmesh-auth-expired", handleAuthExpired);
      window.removeEventListener("proofmesh-auth-change", checkAuth);
    };
  }, [checkAuth]);

  const login = async (email, password, portal = "unified", rememberMe = false) => {
    const data = await authService.login(email, password, portal, rememberMe);
    setToken(data.access_token);
    setUser(data.user);
    return data;
  };

  const googleLogin = async (tokenOrPayload, portal = "unified", rememberMe = true, linkPassword = null) => {
    const data = await authService.googleLogin(tokenOrPayload, portal, rememberMe, linkPassword);
    setToken(data.access_token);
    setUser(data.user);
    return data;
  };

  const linkGoogle = async (tokenOrPayload) => {
    const data = await authService.linkGoogle(tokenOrPayload);
    if (data?.user) setUser(data.user);
    return data;
  };

  const unlinkGoogle = async () => {
    const data = await authService.unlinkGoogle();
    if (data?.user) setUser(data.user);
    return data;
  };

  const setAccountPassword = async (newPassword, confirmPassword) => {
    const data = await authService.setPassword(newPassword, confirmPassword);
    if (data?.user) setUser(data.user);
    return data;
  };

  const changeAccountPassword = async (currentPassword, newPassword, confirmPassword) => {
    const data = await authService.changePassword(currentPassword, newPassword, confirmPassword);
    if (data?.access_token) setToken(data.access_token);
    if (data?.user) setUser(data.user);
    return data;
  };

  const register = async (username, email, password, fullName = null) => {
    return await authService.register(username, email, password, fullName);
  };

  const logout = async () => {
    try {
      await authService.logout();
    } finally {
      setToken(null);
      setUser(null);
    }
  };

  const logoutAll = async () => {
    try {
      await authService.logoutAll();
    } finally {
      setToken(null);
      setUser(null);
    }
  };

  const value = {
    user,
    token,
    isAuthenticated: !!token && !!user,
    isLoading: loading,
    login,
    googleLogin,
    linkGoogle,
    unlinkGoogle,
    setAccountPassword,
    changeAccountPassword,
    register,
    logout,
    logoutAll,
    refreshUser: checkAuth,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

