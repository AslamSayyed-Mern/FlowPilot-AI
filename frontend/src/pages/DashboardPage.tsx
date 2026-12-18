import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, CheckCircle2, GitBranch, PlayCircle, Sparkles, XCircle } from 'lucide-react';
import { apiFetch } from '@/services/workflowApi';
import { useAuthStore } from '@/store/authStore';

export function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const [counts, setCounts] = useState({
    total_workflows: 0,
    active_workflows: 0,
    successful_executions: 0,
    failed_executions: 0,
    pending_approvals: 0,
  });

  useEffect(() => {
    void apiFetch<typeof counts>('/api/dashboard/stats')
      .then(setCounts)
      .catch(() => {});
  }, []);

  const stats = [
    { label: 'Total Workflows', value: String(counts.total_workflows), icon: GitBranch, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Active Workflows', value: String(counts.active_workflows), icon: PlayCircle, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Successful Runs', value: String(counts.successful_executions), icon: CheckCircle2, color: 'text-blue-600 bg-blue-50' },
    { label: 'Failed Runs', value: String(counts.failed_executions), icon: XCircle, color: 'text-rose-600 bg-rose-50' },
    { label: 'Pending Approvals', value: String(counts.pending_approvals), icon: Activity, color: 'text-amber-600 bg-amber-50' },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Welcome back{user?.full_name ? `, ${user.full_name}` : ''}
          </h1>
          <p className="text-sm text-slate-500">
            Describe an automation in plain English or inspect your running workflows.
          </p>
        </div>
        <Link
          to="/creator"
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Sparkles className="h-4 w-4" />
          New AI Workflow
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {stats.map((s) => {
          const Icon = s.icon;
          return (
            <div key={s.label} className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{s.label}</span>
                <div className={`rounded-lg p-2 ${s.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">{s.value}</div>
            </div>
          );
        })}
      </div>

      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
        <Sparkles className="mx-auto h-8 w-8 text-indigo-500" />
        <h2 className="mt-3 text-base font-semibold text-slate-900">No workflows yet</h2>
        <p className="mt-1 text-sm text-slate-500">
          Your workspace is ready. Next phases will unlock the AI Workflow Creator, React Flow visual editor, and execution engine.
        </p>
      </div>
    </div>
  );
}
