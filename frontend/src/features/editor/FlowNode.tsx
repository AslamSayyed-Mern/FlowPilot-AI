import { Handle, Position, type NodeProps } from '@xyflow/react';
import { AlertTriangle, Bot, GitBranch, Play, ShieldAlert, Zap } from 'lucide-react';
import type { NodeCategory } from '@/types/workflow';

export interface FlowNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  category: NodeCategory;
  requiresApproval?: boolean;
  hasError?: boolean;
}

const CATEGORY_STYLES: Record<NodeCategory, { border: string; badge: string; icon: typeof Zap }> = {
  trigger: { border: 'border-emerald-400', badge: 'bg-emerald-50 text-emerald-700', icon: Play },
  action: { border: 'border-indigo-400', badge: 'bg-indigo-50 text-indigo-700', icon: Zap },
  condition: { border: 'border-amber-400', badge: 'bg-amber-50 text-amber-700', icon: GitBranch },
  logic: { border: 'border-slate-400', badge: 'bg-slate-100 text-slate-700', icon: GitBranch },
  ai: { border: 'border-violet-400', badge: 'bg-violet-50 text-violet-700', icon: Bot },
};

export function FlowNode({ data, selected }: NodeProps) {
  const nodeData = data as FlowNodeData;
  const style = CATEGORY_STYLES[nodeData.category] || CATEGORY_STYLES.action;
  const Icon = style.icon;

  return (
    <div
      className={`min-w-[200px] rounded-xl border-2 bg-white px-3.5 py-2.5 shadow-sm transition-shadow ${
        nodeData.hasError ? 'border-red-500 ring-2 ring-red-200' : style.border
      } ${selected ? 'ring-2 ring-indigo-300 shadow-md' : ''}`}
    >
      {nodeData.category !== 'trigger' && (
        <Handle type="target" position={Position.Left} className="!h-3 !w-3 !bg-slate-400" />
      )}

      <div className="flex items-center justify-between gap-2">
        <span className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${style.badge}`}>
          <Icon className="h-3 w-3" />
          {nodeData.category}
        </span>
        <div className="flex items-center gap-1">
          {nodeData.requiresApproval && (
            <span title="Requires Human Approval" className="text-amber-600">
              <ShieldAlert className="h-3.5 w-3.5" />
            </span>
          )}
          {nodeData.hasError && (
            <span title="Validation Error" className="text-red-600">
              <AlertTriangle className="h-3.5 w-3.5" />
            </span>
          )}
        </div>
      </div>

      <div className="mt-1.5 text-sm font-semibold text-slate-900">{nodeData.label}</div>
      <div className="text-[11px] text-slate-400">{nodeData.nodeType}</div>

      <Handle type="source" position={Position.Right} className="!h-3 !w-3 !bg-indigo-500" />
    </div>
  );
}
