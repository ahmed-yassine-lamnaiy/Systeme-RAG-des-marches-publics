// fichier: frontend/src/components/auth/UserMenu.jsx
import { useState } from "react";
import { LogOut } from "lucide-react";
import Spinner from "../ui/Spinner";

// Utilisateur connecté + déconnexion (pied de la barre latérale).
export default function UserMenu({ user, onLogout }) {
  const [leaving, setLeaving] = useState(false);

  const handleLogout = async () => {
    if (leaving) return;
    setLeaving(true);
    try {
      await onLogout();
    } finally {
      setLeaving(false);
    }
  };

  return (
    <div className="flex items-center gap-2.5 rounded-lg px-2 py-1.5">
      <span
        aria-hidden="true"
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-sm font-semibold uppercase text-white"
      >
        {user.username.charAt(0)}
      </span>
      <span className="min-w-0 flex-1 truncate text-sm font-medium" title={user.username}>
        {user.username}
      </span>
      <button
        type="button"
        onClick={handleLogout}
        disabled={leaving}
        aria-label="Se déconnecter"
        title="Se déconnecter"
        className="rounded-lg p-2 text-neutral-500 hover:bg-neutral-200 hover:text-red-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50 dark:hover:bg-neutral-800"
      >
        {leaving ? <Spinner size={16} /> : <LogOut size={16} aria-hidden="true" />}
      </button>
    </div>
  );
}
