import { createContext, type ReactNode, useContext, useMemo, useState } from "react";
import type { AuthResponse } from "../api/client";

const STORAGE_KEY = "twiggy.auth";

type AuthContextValue = {
  auth: AuthResponse | null;
  isLoading: boolean;
  setAuth: (value: AuthResponse) => void;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readStoredAuth(): AuthResponse | null {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? (JSON.parse(stored) as AuthResponse) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [auth, setAuthState] = useState<AuthResponse | null>(readStoredAuth);

  const value = useMemo<AuthContextValue>(
    () => ({
      auth,
      isLoading: false,
      setAuth: (nextAuth) => {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(nextAuth));
        setAuthState(nextAuth);
      },
      logout: () => {
        window.localStorage.removeItem(STORAGE_KEY);
        setAuthState(null);
      },
    }),
    [auth],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
