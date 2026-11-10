// fichier: frontend/src/components/sidebar/NewSessionModal.jsx
import { useState } from "react";
import Modal from "../ui/Modal";
import Spinner from "../ui/Spinner";
import { cn } from "../../utils/cn";

const MODES = [
  {
    value: "CLASSIC",
    label: "Libre (CLASSIC)",
    desc: "Téléversement libre de documents, sans phase imposée.",
  },
  {
    value: "GUIDED",
    label: "Guidé (GUIDED)",
    desc: "Documents et questions rattachés aux phases du marché.",
  },
];

// Modal de création de session : référence (obligatoire) + mode CLASSIC/GUIDED.
export default function NewSessionModal({ open, onClose, onCreate }) {
  const [reference, setReference] = useState("");
  const [mode, setMode] = useState("CLASSIC");
  const [submitting, setSubmitting] = useState(false);

  const reset = () => {
    setReference("");
    setMode("CLASSIC");
    setSubmitting(false);
  };

  const close = () => {
    if (submitting) return;
    reset();
    onClose();
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!reference.trim() || submitting) return;
    setSubmitting(true);
    const session = await onCreate(reference, mode); // null si échec (toast géré par le hook)
    if (session) {
      reset();
      onClose();
    } else {
      setSubmitting(false);
    }
  };

  return (
    <Modal open={open} onClose={close} title="Nouvelle session">
      <form onSubmit={submit} className="flex flex-col gap-4">
        <div>
          <label
            htmlFor="session-reference"
            className="mb-1 block text-sm font-medium text-neutral-700 dark:text-neutral-300"
          >
            Référence du marché
          </label>
          <input
            id="session-reference"
            type="text"
            autoFocus
            value={reference}
            onChange={(e) => setReference(e.target.value)}
            placeholder="ex : AO N°15/2026"
            className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-sm text-neutral-900 placeholder:text-neutral-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-100"
          />
        </div>

        <fieldset>
          <legend className="mb-1 text-sm font-medium text-neutral-700 dark:text-neutral-300">
            Mode
          </legend>
          <div className="flex flex-col gap-2">
            {MODES.map((m) => (
              <label
                key={m.value}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm transition-colors",
                  mode === m.value
                    ? "border-indigo-500 bg-indigo-50 dark:border-indigo-500 dark:bg-indigo-950/40"
                    : "border-neutral-200 hover:bg-neutral-50 dark:border-neutral-700 dark:hover:bg-neutral-800/50"
                )}
              >
                <input
                  type="radio"
                  name="mode"
                  value={m.value}
                  checked={mode === m.value}
                  onChange={() => setMode(m.value)}
                  className="mt-0.5 accent-indigo-600"
                />
                <span>
                  <span className="block font-medium text-neutral-900 dark:text-neutral-100">
                    {m.label}
                  </span>
                  <span className="block text-neutral-500 dark:text-neutral-400">{m.desc}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="mt-1 flex justify-end gap-2">
          <button
            type="button"
            onClick={close}
            disabled={submitting}
            className="rounded-lg px-3 py-2 text-sm font-medium text-neutral-600 hover:bg-neutral-100 disabled:opacity-50 dark:text-neutral-300 dark:hover:bg-neutral-800"
          >
            Annuler
          </button>
          <button
            type="submit"
            disabled={!reference.trim() || submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
          >
            {submitting && <Spinner size={16} className="text-white" />}
            Créer la session
          </button>
        </div>
      </form>
    </Modal>
  );
}
