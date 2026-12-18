import { useEffect, useState } from 'react';
import { Bot, RefreshCw, XCircle } from 'lucide-react';
import { apiFetch } from '@/services/workflowApi';

interface ExecutionStepItem {
  id: string;
  node_id: string;
  node_type: string;
  status: string;
  attempt: number;
  input_redacted: Record<string, unknown> | null;
  output_redacted: Record<string, unknown> | null;
  error_message: string | null;
  retry_count: number;
}

interface ExecutionItem {
  id: string;
  workflow_id: string;
  status: string;
  trigger_type: string;
  error_summary: string | null;
  duration_ms: number | null;
  created_at: string;
  steps?: ExecutionStepItem[];
}

export function ExecutionsPage() {
  const [executions, setExecutions] = useState<ExecutionItem[]>([]);
  const [selected, setSelected] = useState<ExecutionItem | null>(null);
  const [troubleshoot, setTroubleshoot] = useState<{
    root_cause: string;
    meaning: string;
    suggested_fixes: string[];
    safe_to_retry: boolean;
  } | null>(null);

  const loadList = async () => {
    const data = await apiFetch<ExecutionItem[]>('/api/executions');
    setExecutions(data);
  };

  useEffect(() => {
    void loadList();
  }, []);

  const openDetail = async (id: string) => {
    setTroubleshoot(null);
    const detail = await apiFetch<ExecutionItem>(`/api/executions/${id}`);
    setSelected(detail);
  };

  const handleRetry = async (id: string) => {
    const updated = await apiFetch<ExecutionItem>(`/api/executions/${id}/retry`, { method: 'POST' });
    setSelected(updated);
    await loadList();
  };

  const handleCancel = async (id: string) => {
    await apiFetch(`/api/executions/${id}/cancel`, { method: 'POST' });
    await openDetail(id);
    await loadList();
  };

  const handleTroubleshoot = async (id: string) => {
    const res = await apiFetch<{
      root_cause: string;
      meaning: string;
      suggested_fixes: string[];
      safe_to_retry: boolean;
    }>('/api/ai/troubleshoot', {
      method: 'POST',
      body: JSON.stringify({ execution_id: id, question: 'Why did my workflow fail?' }),
    });
    setTroubleshoot(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Execution History</h1>
        <p className="text-sm text-slate-500">Inspect workflow runs, step-level logs, retries, and AI diagnostics.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-2 lg:col-span-5">
          {executions.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              No executions yet. Run or test a workflow from the editor.
            </div>
          ) : (
            executions.map((ex) => (
              <button
                key={ex.id}
                onClick={() => openDetail(ex.id)}
                className={`w-full rounded-xl border p-4 text-left transition-colors ${
                  selected?.id === ex.id ? 'border-indigo-400 bg-indigo-50/40' : 'border-slate-200 bg-white hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-700">{ex.trigger_type} run</span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                    {ex.status}
                  </span>
                </div>
                <div className="mt-1 text-xs text-slate-500">{new Date(ex.created_at).toLocaleString()}</div>
              </button>
            ))
          )}
        </div>

        <div className="lg:col-span-7">
          {selected ? (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-slate-900">Execution {selected.id.slice(0, 8)}</h2>
                  <div className="text-xs text-slate-500">
                    Status: <strong>{selected.status}</strong>
                    {selected.duration_ms != null ? ` · ${selected.duration_ms} ms` : ''}
                  </div>
                </div>
                <div className="flex gap-2">
                  {(selected.status === 'failed' || selected.status === 'cancelled') && (
                    <button
                      onClick={() => handleRetry(selected.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Retry
                    </button>
                  )}
                  {selected.status === 'waiting_approval' && (
                    <button
                      onClick={() => handleCancel(selected.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                  <button
                    onClick={() => handleTroubleshoot(selected.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Bot className="h-3.5 w-3.5" /> AI Troubleshoot
                  </button>
                </div>
              </div>

              {troubleshoot && (
                <div className="rounded-lg border border-violet-200 bg-violet-50 p-4 text-xs text-violet-950">
                  <div className="font-bold">AI Diagnosis: {troubleshoot.root_cause}</div>
                  <p className="mt-1">{troubleshoot.meaning}</p>
                  <ul className="mt-2 list-disc pl-4">
                    {troubleshoot.suggested_fixes.map((fix, i) => (
                      <li key={i}>{fix}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="space-y-2">
                {(selected.steps || []).map((st) => (
                  <div key={st.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>
                        {st.node_id} ({st.node_type})
                      </span>
                      <span>{st.status}</span>
                    </div>
                    {st.error_message && <div className="mt-1 text-red-600">{st.error_message}</div>}
                    {st.output_redacted && (
                      <pre className="mt-2 overflow-x-auto rounded bg-white p-2 text-[11px] text-slate-600">
                        {JSON.stringify(st.output_redacted, null, 2)}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              Select an execution on the left to inspect step logs.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
