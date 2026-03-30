import { createContext, useContext, useEffect, useState } from "react";
import { fetchCurrentUser, loginRequest, signupRequest } from "../api/client";

const AuthContext = createContext(null);

function LoadingScreen() {
  return (
    <div className="app-shell flex min-h-screen items-center justify-center text-primary">
      <div className="surface-card px-6 py-5 text-sm font-medium">Loading platform...</div>
    </div>
  );
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("job_automation_token"));
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem("job_automation_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [booting, setBooting] = useState(true);

  useEffect(() => {
    const syncUser = async () => {
      if (!token) {
        setBooting(false);
        return;
      }

      try {
        const currentUser = await fetchCurrentUser();
        setUser(currentUser);
        localStorage.setItem("job_automation_user", JSON.stringify(currentUser));
      } catch (error) {
        localStorage.removeItem("job_automation_token");
        localStorage.removeItem("job_automation_user");
        setToken(null);
        setUser(null);
      } finally {
        setBooting(false);
      }
    };

    syncUser();
  }, [token]);

  const applySession = (response) => {
    setToken(response.token);
    setUser(response.user);
    localStorage.setItem("job_automation_token", response.token);
    localStorage.setItem("job_automation_user", JSON.stringify(response.user));
  };

  const login = async (payload) => {
    const response = await loginRequest(payload);
    applySession(response);
    return response;
  };

  const signup = async (payload) => {
    const response = await signupRequest(payload);
    applySession(response);
    return response;
  };

  const logout = () => {
    localStorage.removeItem("job_automation_token");
    localStorage.removeItem("job_automation_user");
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
