// fichier: frontend/src/components/layout/Header.jsx
import { useState } from "react";
import { PanelLeft, FolderOpen, Trash2, AlertTriangle } from "lucide-react";
import ThemeToggle from "../ThemeToggle";
import Modal from "../ui/Modal";
import { cn } from "../../utils/cn";

// En-tête de la session active : référence + mode + documents + suppression + thème + menu.
export default function Header({ session, docCount, onOpenDocuments, onToggleSidebar, onDeleteSession }) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const guided = session.mode === "GUIDED";

  return (
    <header className="flex items-center justify-between gap-3 border-b border-neutral-200 bg-white px-4 py-3 dark:border-neutral-800 dark:bg-neutral-900">
      <div className="flex min-w-0 items-center gap-2.5">
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label="Afficher/masquer la liste des sessions"
          className="rounded-lg p-2 text-neutral-500 hover:bg-neutral-100 dark:hover:bg-neutral-800 md:hidden"
        >
          <PanelLeft size={18} aria-hidden="true" />
        </button>
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold" title={session.reference}>
            {session.reference}
          </h1>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
            guided
              ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
              : "bg-neutral-200 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-400"
          )}
        >
          {guided ? "Guidé" : "Libre"}
        </span>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          onClick={onOpenDocuments}
          className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 px-2.5 py-1.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-neutral-700 dark:text-neutral-200 dark:hover:bg-neutral-800"
        >
          <FolderOpen size={16} aria-hidden="true" />
          Documents ({docCount})
        </button>
        <button
          type="button"
          onClick={() => setConfirmOpen(true)}
          aria-label="Supprimer la session"
          title="Supprimer la session"
          className="rounded-lg p-2 text-neutral-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
        >
          <Trash2 size={18} aria-hidden="true" />
        </button>
        <ThemeToggle />
      </div>

      {/* Confirmation de suppression de session */}
      <Modal open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Supprimer la session ?">
        <div className="flex flex-col gap-4">
          <p className="flex items-start gap-2 text-sm text-neutral-600 dark:text-neutral-300">
            <AlertTriangle size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-red-500" />
            <span>
              La session <strong>« {session.reference} »</strong> et <strong>toutes</strong> ses données
              (documents indexés, historique) seront supprimées définitivement. Cette action est irréversible.
            </span>
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setConfirmOpen(false)}
              className="rounded-lg px-3 py-2 text-sm font-medium text-neutral-600 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-800"
            >
              Annuler
            </button>
            <button
              type="button"
              onClick={() => {
                setConfirmOpen(false);
                onDeleteSession(session.id);
              }}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
            >
              Supprimer
            </button>
          </div>
        </div>
      </Modal>
    </header>
  );
}
