import { Fragment } from "react";

// The AI sometimes writes **bold** markdown. Turn it into real bold text,
// without using dangerouslySetInnerHTML, so AI output can never inject markup.
export default function RichText({ text, className = "" }: { text: string; className?: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return (
    <p className={`whitespace-pre-line ${className}`}>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <strong key={i} className="font-medium text-foreground">
            {part}
          </strong>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </p>
  );
}
