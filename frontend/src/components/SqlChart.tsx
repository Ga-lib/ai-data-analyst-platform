import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import type { SqlChartKind, SqlChartSpec, SqlResultData } from "../lib/api";

const COLOR = "#7dd3fc";
const AXIS = { stroke: "#9ca3af", fontSize: 11, tickLine: false };
const TOOLTIP = {
  contentStyle: { background: "#0b1f2e", border: "1px solid #333", borderRadius: 12, color: "#fff" },
  itemStyle: { color: "#fff" },
};
const LABELS: Record<SqlChartKind, string> = { bar: "Bars", line: "Line", scatter: "Dots" };

const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
const full = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
const showNumber = (v: unknown) => (typeof v === "number" ? full.format(v) : String(v));
const shorten = (v: unknown) => (String(v).length > 14 ? `${String(v).slice(0, 13)}…` : String(v));

export default function SqlChart({ spec, result }: { spec: SqlChartSpec; result: SqlResultData }) {
  const [kind, setKind] = useState<SqlChartKind>(spec.type);
  const [measure, setMeasure] = useState(spec.y[0]);

  // Fixed keys, because a column name such as "a.b" would be read as a path by the chart library.
  const data = result.rows.map((row) => ({ x: row[spec.x] ?? "(empty)", y: row[measure] }));
  const margin = { top: 8, right: 16, bottom: 4, left: 0 };
  const grid = <CartesianGrid stroke="#ffffff14" vertical={false} />;
  const yAxis = <YAxis type="number" dataKey="y" name={measure} tickFormatter={(v: number) => compact.format(v)} width={52} {...AXIS} />;

  function chart() {
    if (kind === "scatter") {
      return (
        <ScatterChart margin={margin}>
          {grid}
          <XAxis type="number" dataKey="x" name={spec.x} domain={["auto", "auto"]} tickFormatter={(v: number) => compact.format(v)} {...AXIS} />
          {yAxis}
          <Tooltip {...TOOLTIP} formatter={showNumber} cursor={{ strokeDasharray: "3 3" }} />
          <Scatter data={data} fill={COLOR} isAnimationActive={false} />
        </ScatterChart>
      );
    }
    if (kind === "line") {
      return (
        <LineChart data={data} margin={margin}>
          {grid}
          <XAxis dataKey="x" tickFormatter={shorten} minTickGap={16} {...AXIS} />
          {yAxis}
          <Tooltip {...TOOLTIP} formatter={showNumber} />
          <Line type="linear" dataKey="y" name={measure} stroke={COLOR} strokeWidth={2} dot={data.length <= 24} isAnimationActive={false} />
        </LineChart>
      );
    }
    return (
      <BarChart data={data} margin={margin}>
        {grid}
        <XAxis dataKey="x" tickFormatter={shorten} interval="preserveStartEnd" {...AXIS} />
        {yAxis}
        <Tooltip {...TOOLTIP} formatter={showNumber} cursor={{ fill: "#ffffff10" }} />
        <Bar dataKey="y" name={measure} fill={COLOR} radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false} />
      </BarChart>
    );
  }

  return (
    <figure className="rounded-xl border border-border p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <figcaption className="text-sm font-medium">
          {spec.y.length > 1 ? (
            <label>
              <span className="sr-only">Number to show</span>
              <select
                value={measure}
                onChange={(e) => setMeasure(e.target.value)}
                className="max-w-[14rem] rounded-full border border-input bg-secondary px-3 py-2 text-sm"
              >
                {spec.y.map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
            </label>
          ) : (
            measure
          )}{" "}
          <span className="font-normal text-muted-foreground">by {spec.x}</span>
        </figcaption>
        <div className="flex gap-1" role="group" aria-label="Chart type">
          {spec.types.map((t) => (
            <button
              key={t}
              type="button"
              aria-pressed={kind === t}
              onClick={() => setKind(t)}
              className={`rounded-full px-4 py-2 text-xs ${kind === t ? "bg-white text-black" : "text-muted-foreground hover:text-foreground"}`}
            >
              {LABELS[t]}
            </button>
          ))}
        </div>
      </div>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          {chart()}
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
