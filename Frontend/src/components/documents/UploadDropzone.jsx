// fichier: frontend/src/components/documents/UploadDropzone.jsx
import { useRef, useState } from "react";
import {
  UploadCloud,
  X,
  CheckCircle2,
  AlertCircle,
  Clock,
  Loader2,
  Ban,
  Trash2,
} from "lucide-react";
import { PHASES, COMMON_CATEGORIES } from "../../constants/guided";
import { cn } from "../../utils/cn";

let _sid = 0;
const stagedId = () => `st-${Date.now()}-${_sid++}`;

// Zone de téléversement multi-fichiers (drag & drop + sélection).
// GUIDED : staging local pour choisir phase/catégorie AVANT l'envoi.
// CLASSIC : envoi immédiat.
// items + actions (retry/cancel/remove/clearFinished) proviennent du moteur d'upload (§22).
export default function UploadDropzone({
  mode,
  items,
  onEnqueue,
  onRetry,
  onCancel,
  onRemove,
  onClearFinished,
}) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);
  const [staged, setStaged] = useState([]); // [{ id, file, phase, category }]
  const isGuided = mode === "GUIDED";

  const addFiles = (fileList) => {
    const files = Array.from(fileList);
    if (files.length === 0) return;
    if (isGuided) {
      setStaged((prev) => [
        ...prev,
        ...files.map((file) => ({ id: stagedId(), file, phase: "", category: "" })),
      ]);
    } else {
      // La validation (type/taille/doublon) est faite par le moteur au moment de l'enqueue.
      onEnqueue(files.map((file) => ({ file })));
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    addFiles(e.dataTransfer.files);
  };

  const updateStaged = (id, changes) =>
    setStaged((prev) => prev.map((s) => (s.id === id ? { ...s, ...changes } : s)));
  const removeStaged = (id) => setStaged((prev) => prev.filter((s) => s.id !== id));

  const uploadStaged = () => {
    if (staged.length === 0) return;
    onEnqueue(staged.map((s) => ({ file: s.file, phase: s.phase, category: s.category })));
    setStaged([]);
  };

  const hasFinished = items.some((it) => it.status === "success" || it.status === "cancelled");

  return (
    <div className="flex flex-col gap-3">
      {/* Zone de dépôt */}
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        aria-label="Téléverser des documents PDF"
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed p-6 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
          dragOver
            ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/40"
            : "border-neutral-300 hover:border-indigo-400 dark:border-neutral-700"
        )}
      >
        <UploadCloud size={28} aria-hidden="true" className="text-indigo-500" />
        <p className="text-sm text-neutral-600 dark:text-neutral-300">
          Glissez vos PDF ici, ou <span className="font-medium text-indigo-600">parcourez</span>
        </p>
        <p className="text-xs text-neutral-400">Plusieurs fichiers acceptés · PDF uniquement</p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          multiple
          hidden
          onChange={(e) => {
            addFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {/* Staging GUIDED : phase + catégorie par fichier */}
      {isGuided && staged.length > 0 && (
        <div className="flex flex-col gap-2 rounded-xl border border-neutral-200 p-3 dark:border-neutral-800">
          <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
            À téléverser ({staged.length})
          </p>
          {staged.map((s) => (
            <div key={s.id} className="flex flex-col gap-2 rounded-lg bg-neutral-50 p-2 dark:bg-neutral-800/50">
              <div className="flex items-center justify-between gap-2">
                <span className="min-w-0 flex-1 truncate text-sm">{s.file.name}</span>
                <button
                  type="button"
                  onClick={() => removeStaged(s.id)}
                  aria-label={`Retirer ${s.file.name}`}
                  className="rounded p-1 text-neutral-400 hover:bg-neutral-200 dark:hover:bg-neutral-700"
                >
                  <X size={14} aria-hidden="true" />
                </button>
              </div>
              <div className="flex gap-2">
                <select
                  value={s.phase}
                  onChange={(e) => updateStaged(s.id, { phase: e.target.value })}
                  aria-label={`Phase de ${s.file.name}`}
                  className="min-w-0 flex-1 rounded-md border border-neutral-200 bg-white px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                >
                  <option value="">Phase…</option>
                  {PHASES.map((p) => (
                    <option key={p.value} value={p.value}>
                      {p.label}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  list="category-suggestions"
                  value={s.category}
                  onChange={(e) => updateStaged(s.id, { category: e.target.value })}
                  placeholder="Catégorie"
                  aria-label={`Catégorie de ${s.file.name}`}
                  className="min-w-0 flex-1 rounded-md border border-neutral-200 bg-white px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                />
              </div>
            </div>
          ))}
          <datalist id="category-suggestions">
            {COMMON_CATEGORIES.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
          <button
            type="button"
            onClick={uploadStaged}
            className="mt-1 self-end rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            Téléverser ({staged.length})
          </button>
        </div>
      )}

      {/* File d'upload : un statut clair PAR fichier + actions (annuler / réessayer / retirer) */}
      {items.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
              Documents en cours
            </p>
            {hasFinished && (
              <button
                type="button"
                onClick={onClearFinished}
                className="text-xs text-neutral-400 hover:text-neutral-600 dark:hover:text-neutral-200"
              >
                Effacer terminés
              </button>
            )}
          </div>
          {items.map((it) => (
            <div
              key={it.id}
              className="flex items-center gap-2 rounded-lg border border-neutral-200 px-2.5 py-1.5 text-sm dark:border-neutral-800"
            >
              <StatusIcon status={it.status} />
              <span className="min-w-0 flex-1 truncate" title={it.name}>
                {it.name}
              </span>
              <StatusLabel item={it} />
              {(it.status === "error" || it.status === "cancelled") && (
                <button
                  type="button"
                  onClick={() => onRetry(it.id)}
                  className="rounded px-1.5 py-0.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-400 dark:hover:bg-indigo-950/40"
                >
                  Réessayer
                </button>
              )}
              {(it.status === "queued" || it.status === "uploading") && (
                <button
                  type="button"
                  onClick={() => onCancel(it.id)}
                  aria-label={`Annuler ${it.name}`}
                  title="Annuler"
                  className="rounded p-1 text-neutral-400 hover:bg-neutral-100 dark:hover:bg-neutral-800"
                >
                  <X size={14} aria-hidden="true" />
                </button>
              )}
              {(it.status === "success" || it.status === "error" || it.status === "cancelled") && (
                <button
                  type="button"
                  onClick={() => onRemove(it.id)}
                  aria-label={`Retirer ${it.name} de la liste`}
                  title="Retirer de la liste"
                  className="rounded p-1 text-neutral-400 hover:bg-neutral-100 hover:text-red-600 dark:hover:bg-neutral-800"
                >
                  <Trash2 size={14} aria-hidden="true" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// Libellé d'état (jamais de faux pourcentage : % réel pendant l'envoi, puis statut Backend).
function StatusLabel({ item }) {
  if (item.status === "queued") return <span className="text-xs text-neutral-400">En attente</span>;
  if (item.status === "uploading")
    return <span className="text-xs tabular-nums text-neutral-400">{item.progress}%</span>;
  if (item.status === "success")
    return (
      <span className="text-xs font-medium text-green-600 dark:text-green-400">
        {item.statut === "indexe" ? "Indexé" : item.statut || "Terminé"}
      </span>
    );
  if (item.status === "cancelled") return <span className="text-xs text-neutral-400">Annulé</span>;
  if (item.status === "error")
    return (
      <span className="max-w-[40%] truncate text-xs text-red-500" title={item.error}>
        {item.error}
      </span>
    );
  return null;
}

// Icône d'état d'un fichier.
function StatusIcon({ status }) {
  if (status === "success")
    return <CheckCircle2 size={16} aria-hidden="true" className="shrink-0 text-green-500" />;
  if (status === "error")
    return <AlertCircle size={16} aria-hidden="true" className="shrink-0 text-red-500" />;
  if (status === "uploading")
    return <Loader2 size={16} aria-hidden="true" className="shrink-0 animate-spin text-indigo-500" />;
  if (status === "cancelled")
    return <Ban size={16} aria-hidden="true" className="shrink-0 text-neutral-400" />;
  return <Clock size={16} aria-hidden="true" className="shrink-0 text-neutral-400" />;
}
