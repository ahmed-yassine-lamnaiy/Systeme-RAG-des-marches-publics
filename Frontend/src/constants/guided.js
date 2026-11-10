// fichier: frontend/src/constants/guided.js

// Phases d'un marché public (valeurs EXACTES attendues par le Backend V2).
// `value` = envoyé à l'API ; `label` = affichage FR.
export const PHASES = [
  { value: "PREPARATION", label: "Préparation" },
  { value: "PUBLICATION", label: "Publication" },
  { value: "DEPOT", label: "Dépôt des offres" },
  { value: "EVALUATION", label: "Évaluation" },
  { value: "ATTRIBUTION", label: "Attribution" },
];

// Catégories fréquentes (LIBRES — simple aide de saisie, non imposées par le Backend).
export const COMMON_CATEGORIES = [
  "CPS", // Cahier des Prescriptions Spéciales
  "RC", // Règlement de Consultation
  "CPT", // Cahier des Prescriptions Techniques
  "AO", // Avis d'Appel d'Offres
  "PV", // Procès-Verbal
  "Offre",
  "Autre",
];

// Questions suggérées — mode CLASSIC (générales, aucune phase).
export const SUGGESTED_CLASSIC = [
  "Quel est l'objet de ce marché ?",
  "Quelle est la date limite de dépôt des offres ?",
  "Quels sont les critères d'évaluation des offres ?",
  "Quel est le montant de la caution provisoire ?",
  "Quelles sont les pièces à fournir dans le dossier administratif ?",
];

// Questions suggérées — mode GUIDED, par phase (clé = PHASES[].value).
export const SUGGESTED_BY_PHASE = {
  PREPARATION: [
    "Quel est l'objet et l'estimation du marché ?",
    "Quel est le type de procédure retenu ?",
    "Quelles sont les prescriptions techniques attendues ?",
  ],
  PUBLICATION: [
    "Où et quand l'avis a-t-il été publié ?",
    "Quelle est la date limite de remise des offres ?",
    "Comment obtenir le dossier de consultation ?",
  ],
  DEPOT: [
    "Quelles pièces composent le dossier administratif ?",
    "Quel est le montant de la caution provisoire ?",
    "Sous quelle forme les offres doivent-elles être remises ?",
  ],
  EVALUATION: [
    "Quels sont les critères d'évaluation et leur pondération ?",
    "Comment les offres anormalement basses sont-elles traitées ?",
    "Quelles sont les conditions d'admissibilité des concurrents ?",
  ],
  ATTRIBUTION: [
    "À qui le marché a-t-il été attribué ?",
    "Quel est le montant du marché attribué ?",
    "Quels sont les délais et modalités de notification ?",
  ],
};

// Aide : retourne les suggestions adaptées au mode/phase courant.
export function getSuggestions(mode, phase) {
  if (mode === "GUIDED" && phase && SUGGESTED_BY_PHASE[phase]) {
    return SUGGESTED_BY_PHASE[phase];
  }
  return SUGGESTED_CLASSIC;
}
