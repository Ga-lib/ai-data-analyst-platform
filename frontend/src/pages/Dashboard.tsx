import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import AppHeader from "../components/AppHeader";
import { api, type DatasetItem } from "../lib/api";

export default function Dashboard() {
  const navigate = useNavigate();
  const fileInput = useRef<HTMLInputElement>(null);
  const [datasets, setDatasets] = useState<DatasetItem[] | null>(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    api
      .datasets()
      .then(setDatasets)
      .catch((e: Error) => setError(e.message));
  }, []);

  async function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    setUploading(true);
    try {
      const dataset = await api.upload(file);
      navigate(`/datasets/${dataset.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
      setUploading(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <AppHeader />

      <div className="mt-16 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-6xl leading-none tracking-tight">Your datasets</h1>
          <p className="mt-3 text-muted-foreground">Upload a CSV or Excel file to start.</p>
        </div>
        <div>
          <input ref={fileInput} type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={onFile} />
          <button
            onClick={() => fileInput.current?.click()}
            disabled={uploading}
            className="rounded-full bg-primary px-7 py-3 text-sm font-medium text-primary-foreground transition hover:opacity-90 disabled:opacity-50"
          >
            {uploading ? "Uploading..." : "Upload dataset"}
          </button>
        </div>
      </div>

      {error && <p className="mt-6 text-red-400">{error}</p>}
      {datasets && datasets.length === 0 && <p className="mt-10 text-muted-foreground">No datasets yet. Upload your first file.</p>}

      {datasets && datasets.length > 0 && (
        <div className="mt-8 overflow-hidden rounded-2xl border border-border">
          <table className="w-full text-left text-sm">
            <thead className="bg-secondary text-muted-foreground">
              <tr>
                <th className="px-5 py-3 font-medium">File</th>
                <th className="px-5 py-3 font-medium">Rows</th>
                <th className="px-5 py-3 font-medium">Columns</th>
                <th className="px-5 py-3 font-medium">Type</th>
              </tr>
            </thead>
            <tbody>
              {datasets.map((d) => (
                <tr key={d.id} className="border-t border-border transition hover:bg-white/[0.04]">
                  <td className="px-5 py-3">
                    <Link to={`/datasets/${d.id}`} className="underline-offset-4 hover:underline">
                      {d.original_filename}
                    </Link>
                  </td>
                  <td className="px-5 py-3">{d.row_count}</td>
                  <td className="px-5 py-3">{d.column_count}</td>
                  <td className="px-5 py-3 uppercase text-muted-foreground">{d.file_type}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
