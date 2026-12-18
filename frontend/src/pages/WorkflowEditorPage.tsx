import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { CheckCircle2, Play, Redo2, Save, Trash2, Undo2, Wand2 } from 'lucide-react';
import { FlowNode } from '@/features/editor/FlowNode';
import { definitionToFlow, flowToDefinition } from '@/features/editor/workflowSerializer';
import { aiApi, apiFetch, workflowApi } from '@/services/workflowApi';
import type { NodeSpec, NodeTypeMeta, ValidationResult, WorkflowDefinition, WorkflowRecord } from '@/types/workflow';

const nodeTypes = { flowNode: FlowNode };

export function WorkflowEditorPage() {
  const { id } = useParams<{ id: string }>();
  const [workflow, setWorkflow] = useState<WorkflowRecord | null>(null);
  const [baseDef, setBaseDef] = useState<WorkflowDefinition | null>(null);
  const [palette, setPalette] = useState<NodeTypeMeta[]>([]);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [history, setHistory] = useState<Array<{ nodes: Node[]; edges: Edge[] }>>([]);
  const [future, setFuture] = useState<Array<{ nodes: Node[]; edges: Edge[] }>>([]);
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [aiPrompt, setAiPrompt] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [showRunner, setShowRunner] = useState(false);
  const [payloadInput, setPayloadInput] = useState(
    '{\n  "subject": "Invoice INV-2026-88",\n  "body": "Vendor: Stripe India | Invoice No: INV-2026-88 | Date: 2026-12-18 | Total: 24500"\n}',
  );
  const [lastRun, setLastRun] = useState<{ id: string; status: string } | null>(null);

  useEffect(() => {
    if (!id) return;
    void Promise.all([workflowApi.get(id), workflowApi.listNodes()]).then(([wf, nodeMetas]) => {
      setWorkflow(wf);
      setPalette(nodeMetas);
      if (wf.definition) {
        setBaseDef(wf.definition);
        const flow = definitionToFlow(wf.definition);
        setNodes(flow.nodes);
        setEdges(flow.edges);
      }
    });
  }, [id, setNodes, setEdges]);

  const pushHistory = useCallback(() => {
    setHistory((h) => [...h.slice(-19), { nodes, edges }]);
    setFuture([]);
  }, [nodes, edges]);

  const onConnect = useCallback(
    (params: Connection) => {
      pushHistory();
      setEdges((eds) => addEdge({ ...params, id: `e_${Date.now()}` }, eds));
    },
    [pushHistory, setEdges],
  );

  const handleUndo = () => {
    const prev = history[history.length - 1];
    if (!prev) return;
    setFuture((f) => [...f, { nodes, edges }]);
    setHistory((h) => h.slice(0, -1));
    setNodes(prev.nodes);
    setEdges(prev.edges);
  };

  const handleRedo = () => {
    const next = future[future.length - 1];
    if (!next) return;
    setHistory((h) => [...h, { nodes, edges }]);
    setFuture((f) => f.slice(0, -1));
    setNodes(next.nodes);
    setEdges(next.edges);
  };

  const handleAddNode = (meta: NodeTypeMeta) => {
    pushHistory();
    const newId = `n_${Date.now().toString(36)}`;
    const spec: NodeSpec = {
      id: newId,
      type: meta.type,
      category: meta.category,
      label: meta.label,
      position: { x: 250 + nodes.length * 40, y: 150 + (nodes.length % 3) * 80 },
      config: {},
      approval: { requires_approval: meta.requires_approval_default, risk_level: 'medium' },
    };
    setNodes((nds) => [
      ...nds,
      {
        id: newId,
        type: 'flowNode',
        position: spec.position,
        data: {
          label: spec.label,
          nodeType: spec.type,
          category: spec.category,
          requiresApproval: spec.approval?.requires_approval,
          spec,
        },
      },
    ]);
    setSelectedNodeId(newId);
  };

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedNodeId) ?? null,
    [nodes, selectedNodeId],
  );

  const updateSelectedNodeSpec = (updater: (spec: NodeSpec) => NodeSpec) => {
    if (!selectedNode) return;
    pushHistory();
    setNodes((nds) =>
      nds.map((n) => {
        if (n.id !== selectedNode.id) return n;
        const current = n.data.spec as NodeSpec;
        const nextSpec = updater(current);
        return {
          ...n,
          data: {
            ...n.data,
            label: nextSpec.label,
            requiresApproval: Boolean(nextSpec.approval?.requires_approval),
            spec: nextSpec,
          },
        };
      }),
    );
  };

  const handleDeleteSelected = () => {
    if (!selectedNodeId) return;
    pushHistory();
    setNodes((nds) => nds.filter((n) => n.id !== selectedNodeId));
    setEdges((eds) => eds.filter((e) => e.source !== selectedNodeId && e.target !== selectedNodeId));
    setSelectedNodeId(null);
  };

  const handleSave = async () => {
    if (!id || !baseDef) return;
    setSaving(true);
    setStatusMsg(null);
    try {
      const nextDef = flowToDefinition(baseDef, nodes, edges);
      const updated = await workflowApi.update(id, { definition: nextDef });
      setWorkflow(updated);
      setBaseDef(nextDef);
      const val = await workflowApi.validate(id);
      setValidation(val);
      setStatusMsg(val.valid ? 'Saved & validated.' : 'Saved with validation errors.');
    } finally {
      setSaving(false);
    }
  };

  const handleAIRefine = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!baseDef || !aiPrompt.trim()) return;
    pushHistory();
    const currentDef = flowToDefinition(baseDef, nodes, edges);
    const res = await aiApi.refine(currentDef, aiPrompt);
    setBaseDef(res.definition);
    const flow = definitionToFlow(res.definition);
    setNodes(flow.nodes);
    setEdges(flow.edges);
    setValidation(res.validation);
    setAiPrompt('');
    setStatusMsg(res.explanation);
  };

  const handleRunWorkflow = async (mode: 'test' | 'run') => {
    if (!id) return;
    setStatusMsg(mode === 'test' ? 'Running test execution...' : 'Running live workflow...');
    let parsedPayload: Record<string, unknown> = {};
    try {
      parsedPayload = JSON.parse(payloadInput);
    } catch {
      parsedPayload = { body: payloadInput };
    }
    const res = await apiFetch<{ id: string; status: string }>(`/api/workflows/${id}/${mode}`, {
      method: 'POST',
      body: JSON.stringify({ payload: parsedPayload }),
    });
    setLastRun(res);
    setStatusMsg(`Execution ${res.id.slice(0, 8)} status: ${res.status}`);
  };

  if (!workflow || !baseDef) {
    return <div className="text-sm text-slate-500">Loading workflow editor...</div>;
  }

  const selectedSpec = selectedNode?.data?.spec as NodeSpec | undefined;

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
        <div>
          <h1 className="text-base font-bold text-slate-900">{workflow.name}</h1>
          {statusMsg && <p className="text-xs text-slate-500">{statusMsg}</p>}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={handleUndo} disabled={!history.length} className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40" title="Undo">
            <Undo2 className="h-4 w-4" />
          </button>
          <button onClick={handleRedo} disabled={!future.length} className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40" title="Redo">
            <Redo2 className="h-4 w-4" />
          </button>
          <button onClick={handleSave} disabled={saving} className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50">
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Save & Validate'}
          </button>
          <button onClick={() => setShowRunner((v) => !v)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
            <Play className="h-3.5 w-3.5" />
            Run / Test
          </button>
        </div>
      </div>

      {showRunner && (
        <div className="space-y-2 rounded-xl border border-indigo-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase text-slate-600">Trigger Input Payload (JSON or plain text)</span>
            {lastRun && (
              <div className="flex gap-3 text-xs">
                <Link to="/executions" className="font-semibold text-indigo-600 hover:underline">
                  View Execution Logs
                </Link>
                {lastRun.status === 'waiting_approval' && (
                  <Link to="/approvals" className="font-semibold text-amber-600 hover:underline">
                    Review Pending Approval →
                  </Link>
                )}
              </div>
            )}
          </div>
          <textarea
            rows={4}
            value={payloadInput}
            onChange={(e) => setPayloadInput(e.target.value)}
            className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
          />
          <div className="flex justify-end gap-2">
            <button onClick={() => handleRunWorkflow('test')} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
              Test Run (Mock Adapters)
            </button>
            <button onClick={() => handleRunWorkflow('run')} className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700">
              Run Live (Connected Accounts)
            </button>
          </div>
        </div>
      )}

      {validation && !validation.valid && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">
          {validation.errors.map((err, i) => (
            <div key={i}>• {err.message}</div>
          ))}
        </div>
      )}
      {validation && validation.valid && (
        <div className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5" /> Workflow is valid and ready.
        </div>
      )}

      <div className="grid flex-1 grid-cols-12 gap-3 overflow-hidden">
        <aside className="col-span-2 overflow-y-auto rounded-xl border border-slate-200 bg-white p-3">
          <div className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">Add Nodes</div>
          <div className="space-y-1.5">
            {palette.map((meta) => (
              <button
                key={meta.type}
                onClick={() => handleAddNode(meta)}
                className="w-full rounded-lg border border-slate-200 p-2 text-left hover:border-indigo-300 hover:bg-indigo-50/50"
              >
                <div className="text-[10px] font-bold uppercase text-indigo-600">{meta.category}</div>
                <div className="text-xs font-semibold text-slate-800">{meta.label}</div>
              </button>
            ))}
          </div>
        </aside>

        <div className="col-span-7 overflow-hidden rounded-xl border border-slate-200 bg-white">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            fitView
          >
            <Background />
            <Controls />
            <MiniMap />
          </ReactFlow>
        </div>

        <aside className="col-span-3 flex flex-col gap-3 overflow-y-auto rounded-xl border border-slate-200 bg-white p-4">
          {selectedSpec ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase text-slate-400">Node Inspector</span>
                <button onClick={handleDeleteSelected} className="text-xs text-red-600 hover:underline">
                  <Trash2 className="inline h-3.5 w-3.5" /> Delete
                </button>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Label</label>
                <input
                  value={selectedSpec.label}
                  onChange={(e) => updateSelectedNodeSpec((s) => ({ ...s, label: e.target.value }))}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={Boolean(selectedSpec.approval?.requires_approval)}
                  onChange={(e) =>
                    updateSelectedNodeSpec((s) => ({
                      ...s,
                      approval: {
                        requires_approval: e.target.checked,
                        risk_level: s.approval?.risk_level || 'medium',
                      },
                    }))
                  }
                />
                Require Human Approval
              </label>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Config (JSON)</label>
                <textarea
                  rows={6}
                  key={selectedSpec.id}
                  defaultValue={JSON.stringify(selectedSpec.config, null, 2)}
                  onBlur={(e) => {
                    try {
                      const parsed = JSON.parse(e.target.value);
                      updateSelectedNodeSpec((s) => ({ ...s, config: parsed }));
                    } catch {
                      // Ignore invalid JSON while editing
                    }
                  }}
                  className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                />
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Click any node on the canvas to inspect or edit its configuration.</div>
          )}

          <form onSubmit={handleAIRefine} className="mt-auto space-y-2 border-t border-slate-200 pt-3">
            <div className="text-xs font-bold uppercase text-slate-400">AI Assistant</div>
            <textarea
              rows={3}
              value={aiPrompt}
              onChange={(e) => setAiPrompt(e.target.value)}
              placeholder='e.g. "Add a condition so that invoices above 10000 require manual approval"'
              className="w-full rounded-lg border border-slate-300 p-2 text-xs"
            />
            <button
              type="submit"
              disabled={!aiPrompt.trim()}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
            >
              <Wand2 className="h-3.5 w-3.5" />
              Refine with AI
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
}
