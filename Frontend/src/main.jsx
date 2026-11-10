// fichier: frontend/src/main.jsx
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthProvider } from "./auth/AuthProvider";
import "./index.css";

// Point d'entrée : ThemeProvider (préférence du poste) + AuthProvider (utilisateur connecté).
// UploadProvider est monté par App SOUS l'utilisateur (key={user.id}), plus ici.
ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ThemeProvider>
      <AuthProvider>
        <App />
      </AuthProvider>
    </ThemeProvider>
  </React.StrictMode>
);
