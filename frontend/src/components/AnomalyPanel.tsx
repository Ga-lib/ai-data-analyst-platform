import type { Anomalies } from "../lib/api";
import Card from "./Card";
import RichText from "./RichText";

export default function AnomalyPanel({ anomalies, summary }: { anomalies: Anomalies | null; summary: string | null }) {
  return (
    <Card title="Anomalies">
      {summary && <RichText text={summary} className="text-sm leading-relaxed text-muted-foreground" />}
      {anomalies && (
        <div className="mt-4 space-y-3 text-sm">
          {anomalies.outliers.map((o) => (
            <div key={o.column} className="rounded-xl border border-border p-4">
              <div className="font-medium">
                {o.column}: {o.count} outlier{o.count > 1 ? "s" : ""}
              </div>
              <div className="mt-1 text-muted-foreground">
                Normal range {o.normal_range[0]} to {o.normal_range[1]}
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {o.examples.map((e) => (
                  <span key={e.row_index} className="rounded-full bg-red-400/15 px-3 py-1 text-xs text-red-300">
                    row {e.row_index}: {e.value}
                  </span>
                ))}
              </div>
            </div>
          ))}
          {anomalies.duplicate_rows > 0 && <p className="text-amber-300">{anomalies.duplicate_rows} duplicate rows found.</p>}
          {anomalies.high_missing_columns.map((c) => (
            <p key={c.column} className="text-amber-300">
              {c.column} is missing {c.missing_percent}% of its values.
            </p>
          ))}
          {anomalies.total_flagged === 0 && anomalies.enough_data && <p className="text-emerald-300">No anomalies found.</p>}
          {!anomalies.enough_data && <p className="text-muted-foreground">Too few rows for reliable outlier checks.</p>}
        </div>
      )}
    </Card>
  );
}
