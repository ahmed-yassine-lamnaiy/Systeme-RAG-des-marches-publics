// fichier: frontend/src/components/chat/MarkdownRenderer.jsx
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Rendu Markdown thémé via les classes `prose` de @tailwindcss/typography
// (titres, listes, tableaux GFM), en clair ET en sombre (dark:prose-invert).
export default function MarkdownRenderer({ children }) {
  return (
    <div className="prose prose-sm max-w-none prose-neutral dark:prose-invert prose-pre:bg-neutral-100 dark:prose-pre:bg-neutral-800">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // Liens externes sécurisés.
          a: (props) => <a {...props} target="_blank" rel="noopener noreferrer" />,
          // Tableau scrollable horizontalement sur mobile.
          table: (props) => (
            <div className="overflow-x-auto">
              <table {...props} />
            </div>
          ),
        }}
      >
        {children || ""}
      </ReactMarkdown>
    </div>
  );
}
