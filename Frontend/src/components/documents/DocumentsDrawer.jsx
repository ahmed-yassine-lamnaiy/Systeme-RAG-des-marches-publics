// fichier: frontend/src/components/documents/DocumentsDrawer.jsx
import { useEffect } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "framer-motion";
import { X, FolderOpen } from "lucide-react";
import UploadDropzone from "./UploadDropzone";
import DocumentItem from "./DocumentItem";
import Skeleton from "../ui/Skeleton";

// Tiroir latéral droit (slide-over) : upload + liste des documents de LA session active.
// `upload` = sélecteur session-scoped du moteur : { items, enqueue, retry, cancel, remove, clearFinished }.
export default function DocumentsDrawer({
  open,
  onClose,
  mode,
  documents,
  isLoading,
  onDeleteDocument,
  upload,
}) {
  // Fermeture au clavier (Esc).
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose?.();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-40"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <div className="absolute inset-0 bg-neutral-900/50 backdrop-blur-sm" aria-hidden="true" onClick={onClose} />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-label="Documents de la session"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "tween", duration: 0.25, ease: "easeOut" }}
            className="absolute inset-y-0 right-0 flex w-full max-w-md flex-col border-l border-neutral-200 bg-white shadow-xl dark:border-neutral-800 dark:bg-neutral-900"
          >
            <header className="flex items-center justify-between border-b border-neutral-200 px-4 py-3 dark:border-neutral-800">
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <FolderOpen size={18} aria-hidden="true" className="text-indigo-500" />
                Documents ({documents.length})
              </h2>
              <button
                type="button"
                onClick={onClose}
                aria-label="Fermer le panneau des documents"
                className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100 dark:hover:bg-neutral-800"
              >
                <X size={18} aria-hidden="true" />
              </button>
            </header>

            <div className="scrollbar-thin flex-1 overflow-y-auto p-4">
              <UploadDropzone
                mode={mode}
                items={upload.items}
                onEnqueue={upload.enqueue}
                onRetry={upload.retry}
                onCancel={upload.cancel}
                onRemove={upload.remove}
                onClearFinished={upload.clearFinished}
              />

              <div className="mt-5">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-neutral-400">
                  Documents indexés
                </p>
                {isLoading ? (
                  <div className="flex flex-col gap-2">
                    <Skeleton className="h-12 w-full" />
                    <Skeleton className="h-12 w-full" />
                  </div>
                ) : documents.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-neutral-300 p-4 text-center text-sm text-neutral-500 dark:border-neutral-700 dark:text-neutral-400">
                    Aucun document. Téléversez un PDF pour commencer à interroger ce marché.
                  </p>
                ) : (
                  <ul className="flex flex-col gap-2">
                    {documents.map((doc) => (
                      <DocumentItem key={doc.id} document={doc} onDelete={onDeleteDocument} />
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
