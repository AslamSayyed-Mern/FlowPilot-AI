import type { Edge, Node } from '@xyflow/react';
import type { NodeSpec, WorkflowDefinition } from '@/types/workflow';

export function definitionToFlow(def: WorkflowDefinition): { nodes: Node[]; edges: Edge[] } {
  const nodes: Node[] = def.nodes.map((n) => ({
    id: n.id,
    type: 'flowNode',
    position: { x: n.position?.x ?? 0, y: n.position?.y ?? 0 },
    data: {
      label: n.label,
      nodeType: n.type,
      category: n.category,
      requiresApproval: Boolean(n.approval?.requires_approval),
      spec: n,
    },
  }));

  const edges: Edge[] = def.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    label: e.label || e.condition_branch || undefined,
    data: { condition_branch: e.condition_branch ?? null },
  }));

  return { nodes, edges };
}

export function flowToDefinition(
  base: WorkflowDefinition,
  nodes: Node[],
  edges: Edge[],
): WorkflowDefinition {
  const nodeSpecs: NodeSpec[] = nodes.map((n) => {
    const existing = (n.data?.spec as NodeSpec | undefined) ?? {
      id: n.id,
      type: String(n.data?.nodeType || 'logic.transform'),
      category: (n.data?.category as NodeSpec['category']) || 'action',
      label: String(n.data?.label || 'Step'),
      position: { x: n.position.x, y: n.position.y },
      config: {},
    };
    return {
      ...existing,
      id: n.id,
      label: String(n.data?.label || existing.label),
      position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
    };
  });

  const triggerNode = nodeSpecs.find((n) => n.category === 'trigger');

  return {
    ...base,
    trigger: triggerNode
      ? { ...base.trigger, type: triggerNode.type, config: triggerNode.config }
      : base.trigger,
    nodes: nodeSpecs,
    edges: edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      condition_branch: (e.data?.condition_branch as 'true' | 'false' | null | undefined) ?? null,
      label: typeof e.label === 'string' ? e.label : null,
    })),
  };
}
