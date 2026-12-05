import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import type { ChartSpec } from "../lib/api";
import Card from "./Card";

const COLOR = "#7dd3fc";
const AXIS = { stroke: "#9ca3af", fontSize: 11 };
const TOOLTIP = { contentStyle: { background: "#0b1f2e", border: "1px solid #333", borderRadius: 12, color: "#fff" } };

// Returns the chart element itself (not a wrapper component): ResponsiveContainer
// passes width and height straight to its direct child.
function renderChart(spec: ChartSpec) {
  const grid = <CartesianGrid stroke="#ffffff14" vertical={false} />;

  if (spec.chart_type === "scatter") {
    return (
      <ScatterChart margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        {grid}
        <XAxis type="number" dataKey="x" name={spec.x_label} {...AXIS} />
        <YAxis type="number" dataKey="y" name={spec.y_label} {...AXIS} />
        <Tooltip {...TOOLTIP} cursor={{ strokeDasharray: "3 3" }} />
        <Scatter data={spec.data} fill={COLOR} isAnimationActive={false} />
      </ScatterChart>
    );
  }

  if (spec.chart_type === "line") {
    return (
      <LineChart data={spec.data} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        {grid}
        <XAxis dataKey="date" {...AXIS} />
        <YAxis {...AXIS} />
        <Tooltip {...TOOLTIP} />
        <Line type="monotone" dataKey="value" stroke={COLOR} strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    );
  }

  // histogram and bar share one shape: a label and a count
  const labelKey = spec.chart_type === "histogram" ? "bin" : "label";
  return (
    <BarChart data={spec.data} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
      {grid}
      <XAxis dataKey={labelKey} {...AXIS} interval="preserveStartEnd" />
      <YAxis allowDecimals={false} {...AXIS} />
      <Tooltip {...TOOLTIP} cursor={{ fill: "#ffffff10" }} />
      <Bar dataKey="count" fill={COLOR} radius={[4, 4, 0, 0]} isAnimationActive={false} />
    </BarChart>
  );
}

export default function ChartGrid({ charts }: { charts: ChartSpec[] }) {
  return (
    <Card title="Charts">
      <div className="grid gap-6 md:grid-cols-2">
        {charts.map((spec, i) => (
          <div key={i}>
            <h3 className="mb-2 text-sm font-medium">{spec.title}</h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                {renderChart(spec)}
              </ResponsiveContainer>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
