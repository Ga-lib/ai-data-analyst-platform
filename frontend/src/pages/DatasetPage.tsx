import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AgentTimeline from "../components/AgentTimeline";
import AnomalyPanel from "../components/AnomalyPanel";
import ForecastPanel from "../components/ForecastPanel";
import AppHeader from "../components/AppHeader";
import Card from "../components/Card";
import ChartGrid from "../components/ChartGrid";
import ChatPanel from "../components/ChatPanel";
import RichText from "../components/RichText";
import InsightsList from "../components/InsightsList";
import StatsTable from "../components/StatsTable";
import { api, type Analysis, type DatasetItem } from "../lib/api";

type Tab = "analysis" | "ask";

export default function DatasetPage() {
  const { id = "" } = useParams();
  const [dataset, setDataset] = useState<DatasetItem | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>("analysis");

  // Load the dataset and its newest saved analysis (if any)
  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [datasets, analyses] = await Promise.all([api.datasets(), api.analyses()]);
        if (cancelled) return;
        const found = datasets.find((d) => d.id === id) ?? null;
        setDataset(found);
        const latest = analyses.find((a) => a.dataset_id === id);
        if (found && latest) setAnalysis(await api.analysis(latest.id));
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load the dataset.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const run = useCallback(async () => {
    setError("");
    setRunning(true);
    try {
      setAnalysis(await api.analyze(id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The analysis failed.");
    } finally {
      setRunning(false);
    }
  }, [id]);

  async function download() {
    if (!analysis) return;
    try {
      await api.downloadReport(analysis.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    }
  }

  const tabClass = (t: Tab) =>
    `rounded-full px-5 py-2 text-sm transition ${tab === t ? "bg-white text-black" : "text-muted-foreground hover:text-foreground"}`;

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <AppHeader />

      <Link to="/dashboard" className="mt-10 inline-block text-sm text-muted-foreground hover:text-foreground">
        &larr; All datasets
      </Link>

      {loading && <p className="mt-8 text-muted-foreground">Loading...</p>}
      {!loading && !dataset && <p className="mt-8 text-red-400">{error || "Dataset not found."}</p>}

      {dataset && (
        <>
          <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-5xl leading-none tracking-tight">{dataset.original_filename}</h1>
              <p className="mt-3 text-muted-foreground">
                {dataset.row_count} rows, {dataset.column_count} columns
              </p>
            </div>
            <div className="flex gap-3">
              {analysis && (
                <button onClick={() => void download()} className="liquid-glass rounded-full px-6 py-3 text-sm">
                  Download PDF
                </button>
              )}
              <button
                onClick={() => void run()}
                disabled={running}
                className="rounded-full bg-primary px-6 py-3 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {running ? "Agents working..." : analysis ? "Run again" : "Run analysis"}
              </button>
            </div>
          </div>

          <div className="mt-8 inline-flex gap-1 rounded-full border border-border p-1">
            <button className={tabClass("analysis")} onClick={() => setTab("analysis")}>
              Analysis
            </button>
            <button className={tabClass("ask")} onClick={() => setTab("ask")}>
              Ask your data
            </button>
          </div>

          {error && <p className="mt-6 text-red-400">{error}</p>}

          {tab === "ask" && (
            <div className="mt-6">
              <ChatPanel datasetId={id} />
            </div>
          )}

          {tab === "analysis" && (
            <div className="mt-6 space-y-6">
              {running && <Card>Seven AI agents are analyzing your data. This usually takes 30 to 60 seconds.</Card>}

              {!analysis && !running && <Card>No analysis yet. Click "Run analysis" to start.</Card>}

              {analysis && (
                <>
                  {analysis.understanding_summary && (
                    <Card title="Overview">
                      <RichText text={analysis.understanding_summary} className="text-sm leading-relaxed text-muted-foreground" />
                    </Card>
                  )}
                  {analysis.insights && analysis.insights.length > 0 && <InsightsList insights={analysis.insights} />}
                  {(analysis.anomalies || analysis.anomaly_summary) && (
                    <AnomalyPanel anomalies={analysis.anomalies} summary={analysis.anomaly_summary} />
                  )}
                  {analysis.forecast && <ForecastPanel forecast={analysis.forecast} summary={analysis.forecast_summary} />}
                  <StatsTable stats={analysis.eda_stats} summary={analysis.eda_summary} />
                  {analysis.charts && analysis.charts.length > 0 && <ChartGrid charts={analysis.charts} />}
                  {analysis.cleaning_recommendations && analysis.cleaning_recommendations.length > 0 && (
                    <Card title="Cleaning recommendations">
                      <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                        {analysis.cleaning_recommendations.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </Card>
                  )}
                  {analysis.agent_logs && analysis.agent_logs.length > 0 && <AgentTimeline logs={analysis.agent_logs} />}
                  {analysis.errors && analysis.errors.length > 0 && (
                    <Card title="Notes">
                      <p className="text-sm text-amber-300">Some steps did not finish: {analysis.errors.join("; ")}</p>
                    </Card>
                  )}
                </>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AgentTimeline from "../components/AgentTimeline";
import AnomalyPanel from "../components/AnomalyPanel";
import AppHeader from "../components/AppHeader";
import Card from "../components/Card";
import ChartGrid from "../components/ChartGrid";
import ChatPanel from "../components/ChatPanel";
import RichText from "../components/RichText";
import InsightsList from "../components/InsightsList";
import StatsTable from "../components/StatsTable";
import { api, type Analysis, type DatasetItem } from "../lib/api";

type Tab = "analysis" | "ask";

export default function DatasetPage() {
  const { id = "" } = useParams();
  const [dataset, setDataset] = useState<DatasetItem | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>("analysis");

  // Load the dataset and its newest saved analysis (if any)
  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [datasets, analyses] = await Promise.all([api.datasets(), api.analyses()]);
        if (cancelled) return;
        const found = datasets.find((d) => d.id === id) ?? null;
        setDataset(found);
        const latest = analyses.find((a) => a.dataset_id === id);
        if (found && latest) setAnalysis(await api.analysis(latest.id));
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load the dataset.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const run = useCallback(async () => {
    setError("");
    setRunning(true);
    try {
      setAnalysis(await api.analyze(id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The analysis failed.");
    } finally {
      setRunning(false);
    }
  }, [id]);

  async function download() {
    if (!analysis) return;
    try {
      await api.downloadReport(analysis.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    }
  }

  const tabClass = (t: Tab) =>
    `rounded-full px-5 py-2 text-sm transition ${tab === t ? "bg-white text-black" : "text-muted-foreground hover:text-foreground"}`;

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <AppHeader />

      <Link to="/dashboard" className="mt-10 inline-block text-sm text-muted-foreground hover:text-foreground">
        &larr; All datasets
      </Link>

      {loading && <p className="mt-8 text-muted-foreground">Loading...</p>}
      {!loading && !dataset && <p className="mt-8 text-red-400">{error || "Dataset not found."}</p>}

      {dataset && (
        <>
          <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-5xl leading-none tracking-tight">{dataset.original_filename}</h1>
              <p className="mt-3 text-muted-foreground">
                {dataset.row_count} rows, {dataset.column_count} columns
              </p>
            </div>
            <div className="flex gap-3">
              {analysis && (
                <button onClick={() => void download()} className="liquid-glass rounded-full px-6 py-3 text-sm">
                  Download PDF
                </button>
              )}
              <button
                onClick={() => void run()}
                disabled={running}
                className="rounded-full bg-primary px-6 py-3 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {running ? "Agents working..." : analysis ? "Run again" : "Run analysis"}
              </button>
            </div>
          </div>

          <div className="mt-8 inline-flex gap-1 rounded-full border border-border p-1">
            <button className={tabClass("analysis")} onClick={() => setTab("analysis")}>
              Analysis
            </button>
            <button className={tabClass("ask")} onClick={() => setTab("ask")}>
              Ask your data
            </button>
          </div>

          {error && <p className="mt-6 text-red-400">{error}</p>}

          {tab === "ask" && (
            <div className="mt-6">
              <ChatPanel datasetId={id} />
            </div>
          )}

          {tab === "analysis" && (
            <div className="mt-6 space-y-6">
              {running && <Card>Six AI agents are analyzing your data. This usually takes 30 to 60 seconds.</Card>}

              {!analysis && !running && <Card>No analysis yet. Click "Run analysis" to start.</Card>}

              {analysis && (
                <>
                  {analysis.understanding_summary && (
                    <Card title="Overview">
                      <RichText text={analysis.understanding_summary} className="text-sm leading-relaxed text-muted-foreground" />
                    </Card>
                  )}
                  {analysis.insights && analysis.insights.length > 0 && <InsightsList insights={analysis.insights} />}
                  {(analysis.anomalies || analysis.anomaly_summary) && (
                    <AnomalyPanel anomalies={analysis.anomalies} summary={analysis.anomaly_summary} />
                  )}
                  <StatsTable stats={analysis.eda_stats} summary={analysis.eda_summary} />
                  {analysis.charts && analysis.charts.length > 0 && <ChartGrid charts={analysis.charts} />}
                  {analysis.cleaning_recommendations && analysis.cleaning_recommendations.length > 0 && (
                    <Card title="Cleaning recommendations">
                      <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                        {analysis.cleaning_recommendations.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </Card>
                  )}
                  {analysis.agent_logs && analysis.agent_logs.length > 0 && <AgentTimeline logs={analysis.agent_logs} />}
                  {analysis.errors && analysis.errors.length > 0 && (
                    <Card title="Notes">
                      <p className="text-sm text-amber-300">Some steps did not finish: {analysis.errors.join("; ")}</p>
                    </Card>
                  )}
                </>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
