// fichier: frontend/src/utils/cn.js
import clsx from "clsx";

// Fusionne des classes Tailwind conditionnelles.
// Ex : cn("px-3 py-2", actif && "bg-indigo-600 text-white")
export function cn(...inputs) {
  return clsx(inputs);
}
