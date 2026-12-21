import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Forecast, ForecastSeries } from "../lib/api";
import Card from "./Card";
import RichText from "./RichText";

const AXIS = { stroke: "#9ca3af", fontSize: 11 };
const TOOLTIP = { contentStyle: { background: "#0b1f2e", border: "1px solid #333", borderRadius: 12, color: "#fff" } };
const ARROW = { up: "Rising", down: "Falling", flat: "Flat" } as const;
const TONE = { up: "text-emerald-300", down: "text-red-300", flat: "text-muted-foreground" } as const;

type Row = { date: string; actual?: number; forecast?: number; band?: [number, number] };

// History and forecast share one chart. The forecast line starts at the last real
// point so the two lines join, and the shaded band is the 95% range.
function buildRows(series: ForecastSeries): Row[] {
  const rows: Row[] = series.history.map((h) => ({ date: h.date, actual: h.value }));
  const last = rows[rows.length - 1];
  if (last) last.forecast = last.actual;
  for (const p of series.forecast) rows.push({ date: p.date, forecast: p.value, band: [p.lower, p.upper] });
  return rows;
}

function SeriesChart({ series }: { series: ForecastSeries }) {
  const measure = series.aggregation === "sum" ? "total" : "average";
  return (
    <div className="rounded-xl border border-border p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="font-medium">
          {series.column} <span className="text-sm font-normal text-muted-foreground">({measure} per {series.frequency})</span>
        </div>
        <div className={`text-sm ${TONE[series.direction]}`}>
          {ARROW[series.direction]} {series.change_percent > 0 ? "+" : ""}
          {series.change_percent}% expected
        </div>
      </div>
      <div className="mt-3 h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={buildRows(series)} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
            <CartesianGrid stroke="#ffffff14" vertical={false} />
            <XAxis dataKey="date" {...AXIS} interval="preserveStartEnd" />
            <YAxis {...AXIS} />
            <Tooltip {...TOOLTIP} />
            <Area type="monotone" dataKey="band" stroke="none" fill="#7dd3fc" fillOpacity={0.15} isAnimationActive={false} />
            <Line type="monotone" dataKey="actual" stroke="#7dd3fc" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="forecast" stroke="#fbbf24" strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">
        Method: {series.method}. Based on {series.history_points} past periods.
        {series.backtest_error_percent !== null && ` Test error on recent data: ${series.backtest_error_percent}%.`}
      </p>
    </div>
  );
}

export default function ForecastPanel({ forecast, summary }: { forecast: Forecast; summary: string | null }) {
  return (
    <Card title="Forecast">
      {!forecast.possible && <p className="text-sm text-muted-foreground">{forecast.reason}</p>}
      {summary && <RichText text={summary} className="text-sm leading-relaxed text-muted-foreground" />}
      {forecast.possible && (
        <div className="mt-4 space-y-4">
          {forecast.forecasts.map((s) => (
            <SeriesChart key={s.column} series={s} />
          ))}
          <p className="text-xs text-muted-foreground">Solid line: past data. Dashed line: forecast. Shaded area: 95% range. This is a statistical projection, not a guarantee.</p>
        </div>
      )}
    </Card>
  );
}
