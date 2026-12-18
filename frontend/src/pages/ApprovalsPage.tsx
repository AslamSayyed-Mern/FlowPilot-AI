import { useEffect, useState } from 'react';
import { Check, ShieldAlert, X } from 'lucide-react';
import { apiFetch } from '@/services/workflowApi';

interface ApprovalItem {
  id: string;
  execution_id: string;
  workflow_id: string;
  node_id: string;
  action_description: string;
  target_service: string;
  risk_level: string;
  payload_preview: Record<string, unknown> | null;
  status: string;
  created_at: string;
}

export function ApprovalsPage() {
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const data = await apiFetch<ApprovalItem[]>('/api/approvals');
      setApprovals(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load approvals');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const decide = async (id: string, action: 'approve' | 'reject') => {
    setError(null);
    try {
      await apiFetch(`/api/approvals/${id}/${action}`, { method: 'POST', body: JSON.stringify({}) });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action}`);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Approval Center</h1>
        <p className="text-sm text-slate-500">
          Review and authorize consequential external actions before workflows resume.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading approvals...</div>
      ) : approvals.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No pending or past approvals yet.
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((a) => (
            <div key={a.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-4 w-4 text-amber-600" />
                    <span className="font-semibold text-slate-900">{a.action_description}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                      {a.target_service}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-semibold uppercase ${
                        a.risk_level === 'high'
                          ? 'bg-red-50 text-red-700'
                          : a.risk_level === 'medium'
                            ? 'bg-amber-50 text-amber-700'
                            : 'bg-emerald-50 text-emerald-700'
                      }`}
                    >
                      {a.risk_level} risk
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    Status: <strong>{a.status}</strong> · Created {new Date(a.created_at).toLocaleString()}
                  </div>
                </div>

                {a.status === 'pending' && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => decide(a.id, 'approve')}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <Check className="h-3.5 w-3.5" /> Approve &amp; Resume
                    </button>
                    <button
                      onClick={() => decide(a.id, 'reject')}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700 hover:bg-red-100"
                    >
                      <X className="h-3.5 w-3.5" /> Reject
                    </button>
                  </div>
                )}
              </div>

              {a.payload_preview && (
                <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                  {JSON.stringify(a.payload_preview, null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
