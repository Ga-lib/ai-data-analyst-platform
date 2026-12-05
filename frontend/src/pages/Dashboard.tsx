import { useEffect, useState } from "react";
import { api, type DatasetItem } from "../lib/api";
import { useAuth } from "../lib/auth";

export default function Dashboard() {
  const { user, logout } = useAuth();
  const [datasets, setDatasets] = useState<DatasetItem[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .datasets()
      .then(setDatasets)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <div className="mx-auto max-w-5xl px-6 py-8">
      <header className="flex items-center justify-between">
        <div className="font-display text-3xl tracking-tight">
          Velorah<sup className="text-xs">®</sup>
        </div>
        <div className="flex items-center gap-4 text-sm">
          <span className="text-muted-foreground">{user?.full_name}</span>
          <button onClick={logout} className="liquid-glass rounded-full px-5 py-2 text-foreground">
            Sign out
          </button>
        </div>
      </header>

      <h1 className="mt-16 font-display text-6xl leading-none tracking-tight">Your datasets</h1>
      <p className="mt-3 text-muted-foreground">Upload, analysis and chat arrive in the next step.</p>

      {error && <p className="mt-8 text-red-400">{error}</p>}
      {datasets && datasets.length === 0 && <p className="mt-8 text-muted-foreground">No datasets yet.</p>}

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
                <tr key={d.id} className="border-t border-border">
                  <td className="px-5 py-3">{d.original_filename}</td>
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
