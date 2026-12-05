import type { AgentLog } from "../lib/api";
import Card from "./Card";

export default function AgentTimeline({ logs }: { logs: AgentLog[] }) {
  return (
    <Card title="Agent timeline">
      <ol className="space-y-2">
        {logs.map((log, i) => (
          <li key={i} className="flex items-center gap-3 text-sm">
            <span className={`h-2.5 w-2.5 rounded-full ${log.status === "completed" ? "bg-emerald-400" : "bg-red-400"}`} />
            <span className="flex-1 capitalize">{log.agent_name.replace(/_/g, " ")}</span>
            <span className="text-muted-foreground">{log.duration_seconds}s</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}
