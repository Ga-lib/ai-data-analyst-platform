import { useState, type FormEvent } from "react";
import { api, type AskSqlResponse } from "../lib/api";
import Card from "./Card";
import ResultView from "./ResultView";
import RichText from "./RichText";
import SqlChart from "./SqlChart";

interface Entry {
  id: number;
  question: string;
  reply?: AskSqlResponse;
  error?: string;
}

const SUGGESTIONS = ["How many rows are there?", "Show 5 rows", "How many missing values does each column have?"];

export default function SqlPanel({ datasetId }: { datasetId: string }) {
  const [entries, setEntries] = useState<Entry[]>([]); // newest first
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);

  async function ask(text: string) {
    const clean = text.trim();
    if (clean.length < 3 || busy) return;
    const id = Date.now();
    const finish = (done: Partial<Entry>) => setEntries((all) => all.map((e) => (e.id === id ? { ...e, ...done } : e)));
    setQuestion("");
    setBusy(true);
    setEntries((all) => [{ id, question: clean }, ...all]);
    try {
      finish({ reply: await api.askSql(datasetId, clean) });
    } catch (err) {
      finish({ error: err instanceof Error ? err.message : "Something went wrong." });
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void ask(question);
  }

  return (
    <Card title="Ask in SQL">
      <p className="text-sm text-muted-foreground">
        Ask in plain English. You get the SQL that ran, the real result and a chart. The query can only read this file.
      </p>

      <form onSubmit={onSubmit} className="mt-5 flex gap-3">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          aria-label="Your question"
          placeholder="What are the total sales per month?"
          className="min-w-0 flex-1 rounded-full border border-input bg-secondary/60 px-5 py-3 text-sm outline-none placeholder:text-muted-foreground focus:border-white/40"
        />
        <button
          type="submit"
          disabled={busy || question.trim().length < 3}
          className="rounded-full bg-primary px-6 py-3 text-sm font-medium text-primary-foreground disabled:opacity-40"
        >
          Ask
        </button>
      </form>

      {entries.length === 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button key={s} onClick={() => void ask(s)} className="liquid-glass rounded-full px-4 py-2 text-sm">
              {s}
            </button>
          ))}
        </div>
      )}

      <div aria-live="polite">
        {entries.map(({ id, question: asked, reply, error }) => (
          <article key={id} className="mt-6 space-y-4 border-t border-border pt-6">
            <h3 className="font-medium">{asked}</h3>
            {!reply && !error && <p className="text-sm text-muted-foreground">Writing and running the query...</p>}
            {error && <p className="text-sm text-red-400">{error}</p>}
            {reply && (
              <>
                <RichText text={reply.explanation} className="text-sm leading-relaxed" />
                {reply.error && <p className="text-xs text-muted-foreground">This query was refused or failed: {reply.error}</p>}
                {reply.sql && (
                  <pre className="overflow-x-auto rounded-xl bg-black/30 p-4 text-xs leading-relaxed" tabIndex={0} aria-label="SQL query">
                    {reply.sql}
                  </pre>
                )}
                {reply.chart && reply.result && <SqlChart spec={reply.chart} result={reply.result} />}
                {reply.result && reply.result.rows.length > 0 && (
                  <>
                    <ResultView result={{ type: "table", ...reply.result, total_rows: reply.result.rows.length }} />
                    {reply.result.truncated && (
                      <p className="text-xs text-muted-foreground">Only the first {reply.result.rows.length} rows are shown.</p>
                    )}
                  </>
                )}
              </>
            )}
          </article>
        ))}
      </div>
    </Card>
  );
}
