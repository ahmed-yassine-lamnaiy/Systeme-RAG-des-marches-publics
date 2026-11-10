// fichier: frontend/src/components/sidebar/Sidebar.jsx
import { useMemo, useState } from "react";
import { PanelLeftClose, Plus } from "lucide-react";
import SearchBar from "./SearchBar";
import SessionList from "./SessionList";
import NewSessionModal from "./NewSessionModal";
import UserMenu from "../auth/UserMenu";
import Skeleton from "../ui/Skeleton";
import { cn } from "../../utils/cn";

// Barre latérale : nouvelle session + recherche + sessions de l'utilisateur + menu utilisateur.
// Statique sur desktop ; hors-écran (translate-x) et superposée sur mobile.
export default function Sidebar({
  open,
  onClose,
  sessions,
  activeSessionId,
  isLoading,
  onSelect,
  onCreate,
  user,
  onLogout,
}) {
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);

  // Filtre local sur la référence du marché.
  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter((s) => s.reference.toLowerCase().includes(q));
  }, [sessions, search]);

  return (
    <>
      <aside
        aria-label="Sessions (marchés publics)"
        className={cn(
          "fixed inset-y-0 left-0 z-30 flex w-72 flex-col gap-3 border-r border-neutral-200 bg-neutral-100 p-3 transition-transform dark:border-neutral-800 dark:bg-neutral-900",
          "md:static md:z-auto md:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            <Plus size={16} aria-hidden="true" /> Nouvelle session
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer le menu"
            className="rounded-lg p-2 text-neutral-500 hover:bg-neutral-200 dark:hover:bg-neutral-800 md:hidden"
          >
            <PanelLeftClose size={18} aria-hidden="true" />
          </button>
        </div>

        <SearchBar value={search} onChange={setSearch} />

        <div className="px-1 text-xs font-semibold uppercase tracking-wide text-neutral-400">
          Sessions
        </div>
        <nav aria-label="Liste des sessions" className="scrollbar-thin -mx-1 flex-1 overflow-y-auto px-1">
          {isLoading ? (
            <div className="flex flex-col gap-2 p-1">
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-11/12" />
            </div>
          ) : (
            <SessionList
              sessions={filtered}
              activeSessionId={activeSessionId}
              onSelect={(id) => {
                onSelect(id);
                onClose?.(); // referme la sidebar sur mobile après sélection
              }}
            />
          )}
        </nav>

        <div className="-mx-1 border-t border-neutral-200 px-1 pt-2 dark:border-neutral-800">
          <UserMenu user={user} onLogout={onLogout} />
        </div>
      </aside>

      <NewSessionModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreate={onCreate}
      />
    </>
  );
}
