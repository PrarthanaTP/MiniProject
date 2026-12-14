
import { Link } from "react-router-dom";

export default function Navbar({ children }) {
  return (
    <header className="sticky top-0 z-50 border-b border-white/10 bg-ink text-white shadow-sm">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 md:px-8">
        <Link to="/" className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent text-lg font-bold text-white shadow-sm">
            &lt;/&gt;
          </div>
          <div>
            <span className="block text-base font-semibold tracking-tight">
              Codebase Assistant
            </span>
            <span className="hidden text-xs text-white/55 sm:block">
              AI-powered repository onboarding
            </span>
          </div>
        </Link>

        <div className="min-w-0 truncate text-sm text-white/70">
          {children}
        </div>
      </div>
    </header>
  );
}
