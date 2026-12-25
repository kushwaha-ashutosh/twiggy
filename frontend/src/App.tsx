import { useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./auth/AuthProvider";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { Login } from "./pages/Login";
import { Profile } from "./pages/Profile";
import { Register } from "./pages/Register";
import { Discovery } from "./pages/Discovery";
import { Genie } from "./pages/Genie";

function Routes() {
  const { auth } = useAuth();
  const [path, setPath] = useState(window.location.pathname);

  useEffect(() => {
    const updatePath = () => setPath(window.location.pathname);
    window.addEventListener("popstate", updatePath);
    return () => window.removeEventListener("popstate", updatePath);
  }, []);

  if (!auth) return path === "/register" ? <Register /> : <Login />;
  return <ProtectedRoute>{path === "/profile" ? <Profile /> : path === "/genie" ? <Genie /> : <Discovery />}</ProtectedRoute>;
}

export function App() {
  return <AuthProvider><Routes /></AuthProvider>;
}
