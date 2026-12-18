import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Copy, Edit, Plus, Sparkles, Trash2 } from 'lucide-react';
import { workflowApi } from '@/services/workflowApi';
import type { WorkflowDefinition, WorkflowRecord } from '@/types/workflow';

export function WorkflowsPage() {
  const navigate = useNavigate();
  const [workflows, setWorkflows] = useState<WorkflowRecord[]>([]);
  const [templates, setTemplates] = useState<
    Array<{ template_key: string; name: string; description: string; definition: WorkflowDefinition }>
  >([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [wfs, tpls] = await Promise.all([workflowApi.list(), workflowApi.listTemplates()]);
      setWorkflows(wfs);
      setTemplates(tpls);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workflows');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleClone = async (key: string) => {
    try {
      const created = await workflowApi.cloneTemplate(key);
      navigate(`/workflows/${created.id}/edit`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clone template');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await workflowApi.remove(id);
      setWorkflows((prev) => prev.filter((w) => w.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete workflow');
    }
  };

  const handleCreateBlank = async () => {
    const created = await workflowApi.create({
      name: 'Untitled Workflow',
      description: 'New automation workflow',
      definition: {
        schema_version: '1.0',
        name: 'Untitled Workflow',
        description: '',
        trigger: { type: 'trigger.manual', config: {} },
        nodes: [
          {
            id: 'n1',
            type: 'trigger.manual',
            category: 'trigger',
            label: 'Manual Trigger',
            position: { x: 100, y: 150 },
            config: {},
          },
        ],
        edges: [],
      },
    });
    navigate(`/workflows/${created.id}/edit`);
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Workflows</h1>
          <p className="text-sm text-slate-500">Manage your automations or start from a verified template.</p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/creator"
            className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100"
          >
            <Sparkles className="h-4 w-4" />
            AI Creator
          </Link>
          <button
            onClick={handleCreateBlank}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Blank Workflow
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">Saved Workflows</h2>
        {loading ? (
          <div className="text-sm text-slate-500">Loading workflows...</div>
        ) : workflows.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            No workflows yet. Use <strong>AI Creator</strong> or clone a template below.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {workflows.map((wf) => (
              <div key={wf.id} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-semibold text-slate-900">{wf.name}</h3>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                      {wf.status}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-500">{wf.description || 'No description'}</p>
                </div>
                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <Link
                    to={`/workflows/${wf.id}/edit`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline"
                  >
                    <Edit className="h-3.5 w-3.5" />
                    Open Editor
                  </Link>
                  <button
                    onClick={() => handleDelete(wf.id)}
                    className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-800">Workflow Templates</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {templates.map((tpl) => (
            <div key={tpl.template_key} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5">
              <div>
                <h3 className="font-semibold text-slate-900">{tpl.name}</h3>
                <p className="mt-1 text-xs text-slate-500">{tpl.description}</p>
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs text-slate-400">{tpl.definition.nodes.length} nodes</span>
                <button
                  onClick={() => handleClone(tpl.template_key)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Copy className="h-3.5 w-3.5" />
                  Use Template
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
