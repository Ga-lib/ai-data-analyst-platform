import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, type AskResultData } from "../lib/api";
import Card from "./Card";
import RichText from "./RichText";
import ResultView from "./ResultView";

interface Message {
  role: "user" | "assistant";
  text: string;
  code?: string | null;
  result?: AskResultData | null;
}

const SUGGESTIONS = ["How many rows are there?", "Show the first 5 rows", "Which columns have missing values?"];

export default function ChatPanel({ datasetId }: { datasetId: string }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function ask(text: string) {
    const clean = text.trim();
    if (clean.length < 3 || busy) return;
    setQuestion("");
    setMessages((m) => [...m, { role: "user", text: clean }]);
    setBusy(true);
    try {
      const reply = await api.ask(datasetId, clean, conversationId);
      setConversationId(reply.conversation_id);
      setMessages((m) => [...m, { role: "assistant", text: reply.answer, code: reply.code, result: reply.result }]);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Something went wrong.";
      setMessages((m) => [...m, { role: "assistant", text: message }]);
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void ask(question);
  }

  return (
    <Card title="Ask your data">
      <div className="max-h-[28rem] space-y-4 overflow-y-auto pr-1">
        {messages.length === 0 && (
          <div>
            <p className="text-sm text-muted-foreground">Ask a question in plain English. Try one of these:</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => void ask(s)} className="liquid-glass rounded-full px-4 py-2 text-sm">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-white/10 px-4 py-2 text-sm">
              {m.text}
            </div>
          ) : (
            <div key={i} className="max-w-[95%] space-y-3">
              <RichText text={m.text} className="text-sm leading-relaxed" />
              {m.result && <ResultView result={m.result} />}
              {m.code && (
                <details className="text-xs text-muted-foreground">
                  <summary className="cursor-pointer">Show the code that ran</summary>
                  <pre className="mt-2 overflow-x-auto rounded-xl bg-black/30 p-3 text-foreground">{m.code}</pre>
                </details>
              )}
            </div>
          ),
        )}
        {busy && <p className="text-sm text-muted-foreground">Thinking...</p>}
        <div ref={bottom} />
      </div>

      <form onSubmit={onSubmit} className="mt-5 flex gap-3">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          placeholder="Which category has the highest total sales?"
          className="flex-1 rounded-full border border-input bg-secondary/60 px-5 py-3 text-sm outline-none placeholder:text-muted-foreground focus:border-white/40"
        />
        <button
          type="submit"
          disabled={busy || question.trim().length < 3}
          className="rounded-full bg-primary px-6 py-3 text-sm font-medium text-primary-foreground disabled:opacity-40"
        >
          Ask
        </button>
      </form>
    </Card>
  );
}
