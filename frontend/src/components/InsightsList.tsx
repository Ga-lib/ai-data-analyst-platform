import type { Insight } from "../lib/api";
import Card from "./Card";
import RichText from "./RichText";

const STYLES: Record<Insight["severity"], string> = {
  info: "bg-sky-400/15 text-sky-300",
  warning: "bg-amber-400/15 text-amber-300",
  critical: "bg-red-400/15 text-red-300",
};

export default function InsightsList({ insights }: { insights: Insight[] }) {
  return (
    <Card title="Key insights">
      <ul className="space-y-4">
        {insights.map((item, i) => (
          <li key={i}>
            <div className="flex items-center gap-2">
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium uppercase ${STYLES[item.severity] ?? STYLES.info}`}>
                {item.severity}
              </span>
              <h3 className="font-medium">{item.title}</h3>
            </div>
            <RichText text={item.description} className="mt-1 text-sm text-muted-foreground" />
          </li>
        ))}
      </ul>
    </Card>
  );
}
