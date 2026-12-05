import type { EdaStats } from "../lib/api";
import Card from "./Card";
import RichText from "./RichText";

export default function StatsTable({ stats, summary }: { stats: EdaStats | null; summary: string | null }) {
  const numeric = Object.entries(stats?.numerical_summary ?? {});
  const correlations = stats?.correlations ?? [];
  return (
    <Card title="Statistics">
      {summary && <RichText text={summary} className="text-sm leading-relaxed text-muted-foreground" />}
      {numeric.length > 0 && (
        <div className="mt-4 overflow-x-auto rounded-xl border border-border">
          <table className="w-full text-left text-sm">
            <thead className="bg-secondary text-muted-foreground">
              <tr>
                {["Column", "Mean", "Median", "Std", "Min", "Max"].map((h) => (
                  <th key={h} className="px-4 py-2 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {numeric.map(([col, s]) => (
                <tr key={col} className="border-t border-border">
                  <td className="px-4 py-2">{col}</td>
                  <td className="px-4 py-2">{s.mean}</td>
                  <td className="px-4 py-2">{s.median}</td>
                  <td className="px-4 py-2">{s.std}</td>
                  <td className="px-4 py-2">{s.min}</td>
                  <td className="px-4 py-2">{s.max}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {correlations.length > 0 && (
        <p className="mt-4 text-sm text-muted-foreground">
          Correlations:{" "}
          {correlations.map((c) => `${c.column_a} and ${c.column_b} (${c.correlation})`).join(", ")}
        </p>
      )}
    </Card>
  );
}
