import { Link } from "react-router-dom";

export default function Navbar({ children }) {
  return (
    <header className="h-14 bg-ink text-white">
      <div className="flex h-full items-center justify-between gap-4 px-5">
        <Link to="/" className="font-semibold tracking-tight">
          Codebase onboarding
        </Link>
        <div className="min-w-0 truncate text-sm text-white/70">{children}</div>
      </div>
    </header>
  );
}
