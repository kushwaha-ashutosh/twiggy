import type { ReactNode } from "react";
import { useAuth } from "../auth/AuthProvider";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { auth, isLoading } = useAuth();
  if (isLoading) return <main className="shell"><p>Loading your account…</p></main>;
  if (!auth) return <main className="shell"><p>Please sign in to continue.</p></main>;
  return <>{children}</>;
}
