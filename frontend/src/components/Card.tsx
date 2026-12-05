import type { ReactNode } from "react";

export default function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-border bg-white/[0.03] p-6 ${className}`}>
      {title && <h2 className="mb-4 font-display text-3xl tracking-tight">{title}</h2>}
      {children}
    </section>
  );
}
