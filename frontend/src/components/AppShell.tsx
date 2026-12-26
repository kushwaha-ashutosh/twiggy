import type { ReactNode } from "react";
import { useAuth } from "../auth/AuthProvider";
import { Icon } from "./Icon";

export function navigate(path: string) {
  window.history.pushState({}, "", path);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

const items = [
  { href: "/", label: "Discover", icon: "compass" as const },
  { href: "/genie", label: "Genie", icon: "chat" as const, featured: true },
  { href: "/profile", label: "Profile", icon: "user" as const },
];

export function AppShell({ children, activePath }: { children: ReactNode; activePath: string }) {
  const { auth, logout } = useAuth();
  return (
    <div className="app-shell">
      <aside className="side-nav">
        <a className="brand" href="/genie" onClick={(event) => { event.preventDefault(); navigate("/genie"); }}>
          <span className="brand-mark"><Icon name="spark" size={21} /></span>
          <span><strong>Twiggy</strong><small>Genie</small></span>
        </a>
        <div className="nav-intro">Your food, thoughtfully found.</div>
        <nav aria-label="Primary navigation">
          {items.map((item) => (
            <a
              className={`nav-link ${item.featured ? "nav-link-featured" : ""} ${activePath === item.href ? "active" : ""}`}
              href={item.href}
              aria-current={activePath === item.href ? "page" : undefined}
              key={item.href}
              onClick={(event) => { event.preventDefault(); navigate(item.href); }}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
              {item.featured && <span className="nav-ai-dot">AI</span>}
            </a>
          ))}
        </nav>
        <div className="side-nav-bottom">
          <div className="privacy-note"><Icon name="shield" size={17} /><span>Your dietary preferences stay yours.</span></div>
          <button className="nav-link nav-signout" onClick={logout}><Icon name="x" size={18} /><span>Sign out</span></button>
        </div>
      </aside>
      <div className="content-shell">
        <header className="mobile-header">
          <a className="brand" href="/genie" onClick={(event) => { event.preventDefault(); navigate("/genie"); }}>
            <span className="brand-mark"><Icon name="spark" size={19} /></span>
            <span><strong>Twiggy</strong><small>Genie</small></span>
          </a>
          <span className="mobile-user">{auth?.email?.split("@")[0]}</span>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
