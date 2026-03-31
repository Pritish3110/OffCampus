import { createContext, useContext, useEffect, useState } from "react";
import { fetchCurrentUser, loginRequest, signupRequest } from "../api/client";

const AuthContext = createContext(null);
const TOKEN_KEY = "job_automation_token";
const USER_KEY = "job_automation_user";

function readStoredValue(key) {
  return localStorage.getItem(key) || sessionStorage.getItem(key);
}

function clearStoredSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

function getActiveStorage() {
  return localStorage.getItem(TOKEN_KEY) ? localStorage : sessionStorage;
}

function LoadingScreen() {
  return (
    <div className="app-shell flex min-h-screen items-center justify-center">
      <div className="surface-card px-6 py-5 text-sm font-medium">Loading platform...</div>
    </div>
  );
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => readStoredValue(TOKEN_KEY));
  const [user, setUser] = useState(() => {
    const raw = readStoredValue(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  });
  const [booting, setBooting] = useState(true);

  const refreshUser = async () => {
    const currentUser = await fetchCurrentUser();
    setUser(currentUser);
    getActiveStorage().setItem(USER_KEY, JSON.stringify(currentUser));
    return currentUser;
  };

  useEffect(() => {
    const syncUser = async () => {
      if (!token) {
        setBooting(false);
        return;
      }

      try {
        await refreshUser();
      } catch (error) {
        clearStoredSession();
        setToken(null);
        setUser(null);
      } finally {
        setBooting(false);
      }
    };

    syncUser();
  }, [token]);

  const applySession = (response, rememberMe = true) => {
    clearStoredSession();
    const storage = rememberMe ? localStorage : sessionStorage;
    setToken(response.token);
    setUser(response.user);
    storage.setItem(TOKEN_KEY, response.token);
    storage.setItem(USER_KEY, JSON.stringify(response.user));
  };

  const login = async (payload) => {
    const { remember_me = true, ...requestPayload } = payload;
    const response = await loginRequest(requestPayload);
    applySession(response, remember_me);
    return response;
  };

  const signup = async (payload) => {
    const { remember_me = true, ...requestPayload } = payload;
    const response = await signupRequest(requestPayload);
    applySession(response, remember_me);
    return response;
  };

  const logout = () => {
    clearStoredSession();
    setToken(null);
    setUser(null);
  };

  if (booting) {
    return <LoadingScreen />;
  }

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        login,
        signup,
        refreshUser,
        logout,
        isAuthenticated: Boolean(token)
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return context;
}
