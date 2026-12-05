import { Link } from "react-router-dom";
import { useAuth } from "../lib/auth";

export default function AppHeader() {
  const { user, logout } = useAuth();
  return (
    <header className="flex items-center justify-between">
      <Link to="/dashboard" className="font-display text-3xl tracking-tight">
        Velorah<sup className="text-xs">®</sup>
      </Link>
      <div className="flex items-center gap-4 text-sm">
        <span className="text-muted-foreground">{user?.full_name}</span>
        <button onClick={logout} className="liquid-glass rounded-full px-5 py-2 text-foreground">
          Sign out
        </button>
      </div>
    </header>
  );
}
