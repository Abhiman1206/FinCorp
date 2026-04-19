import { createContext, useContext, useMemo, useState } from "react";

import { STORAGE_KEY_API_TOKEN } from "../config/env";
import { validateApiKey } from "../services/fincorpApi";

const AuthContext = createContext(null);

function readTokenFromStorage() {
  return window.localStorage.getItem(STORAGE_KEY_API_TOKEN) || "";
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(readTokenFromStorage);

  const login = async (apiKey) => {
    const cleaned = apiKey.trim();
    const isValid = await validateApiKey(cleaned);
    if (!isValid) {
      return false;
    }

    window.localStorage.setItem(STORAGE_KEY_API_TOKEN, cleaned);
    setToken(cleaned);
    return true;
  };

  const logout = () => {
    window.localStorage.removeItem(STORAGE_KEY_API_TOKEN);
    setToken("");
  };

  const value = useMemo(
    () => ({
      token,
      isAuthenticated: Boolean(token),
      login,
      logout,
    }),
    [token],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}
