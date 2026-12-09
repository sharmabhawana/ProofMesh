import axios from "axios";

const resolveBaseUrl = () => {
  const envUrl = import.meta.env.VITE_API_BASE_URL;
  if (
    typeof window !== "undefined" &&
    (window.location.hostname.includes("onrender.com") ||
      window.location.hostname.includes("vercel.app"))
  ) {
    if (!envUrl || envUrl.includes("localhost") || envUrl.includes("127.0.0.1")) {
      return "https://proofmesh-backend.onrender.com";
    }
  }
  return envUrl || "http://127.0.0.1:8000";
};

export const API_BASE_URL = resolveBaseUrl();

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 30000,
});

// Request interceptor: inject JWT token from persistent or session storage
api.interceptors.request.use(
  (config) => {
    const token =
      localStorage.getItem("proofmesh_token") ||
      sessionStorage.getItem("proofmesh_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: handle 401 Unauthorized
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // Clear token across both storage scopes if invalid or expired
      const hadToken = !!(
        localStorage.getItem("proofmesh_token") ||
        sessionStorage.getItem("proofmesh_token")
      );
      localStorage.removeItem("proofmesh_token");
      localStorage.removeItem("proofmesh_user");
      sessionStorage.removeItem("proofmesh_token");
      sessionStorage.removeItem("proofmesh_user");
      if (hadToken) {
        window.dispatchEvent(new CustomEvent("proofmesh-auth-expired"));
      }
    }
    return Promise.reject(error);
  }
);

export default api;

