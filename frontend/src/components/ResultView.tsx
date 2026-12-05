import type { AskResultData } from "../lib/api";

const show = (v: string | number | boolean | null) => (v === null ? "" : String(v));

export default function ResultView({ result }: { result: AskResultData }) {
  if (result.type === "scalar") {
    return <div className="rounded-xl bg-secondary px-4 py-3 text-lg">{show(result.value)}</div>;
  }
  if (result.type === "list") {
    return (
      <div className="flex flex-wrap gap-2">
        {result.items.map((item, i) => (
          <span key={i} className="rounded-full bg-secondary px-3 py-1 text-sm">
            {show(item)}
          </span>
        ))}
        {result.total_items > result.items.length && <span className="text-sm text-muted-foreground">+{result.total_items - result.items.length} more</span>}
      </div>
    );
  }
  if (result.type === "dict") {
    return (
      <table className="w-full text-left text-sm">
        <tbody>
          {Object.entries(result.items).map(([k, v]) => (
            <tr key={k} className="border-t border-border">
              <td className="py-1.5 pr-4 text-muted-foreground">{k}</td>
              <td className="py-1.5">{show(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  return (
    <div>
      <div className="overflow-x-auto rounded-xl border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-secondary text-muted-foreground">
            <tr>
              {result.columns.map((c) => (
                <th key={c} className="px-3 py-2 font-medium">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, i) => (
              <tr key={i} className="border-t border-border">
                {result.columns.map((c) => (
                  <td key={c} className="px-3 py-2">
                    {show(row[c] ?? null)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.total_rows > result.rows.length && (
        <p className="mt-1 text-xs text-muted-foreground">
          Showing {result.rows.length} of {result.total_rows} rows.
        </p>
      )}
    </div>
  );
}
