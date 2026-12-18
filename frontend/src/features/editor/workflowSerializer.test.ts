import { describe, expect, it } from 'vitest';
import { definitionToFlow, flowToDefinition } from './workflowSerializer';
import type { WorkflowDefinition } from '@/types/workflow';

describe('workflowSerializer', () => {
  it('round-trips WorkflowDefinition through React Flow nodes and edges', () => {
    const def: WorkflowDefinition = {
      schema_version: '1.0',
      name: 'Test Flow',
      description: 'Round-trip test',
      trigger: { type: 'trigger.manual', config: {} },
      nodes: [
        {
          id: 'n1',
          type: 'trigger.manual',
          category: 'trigger',
          label: 'Manual Start',
          position: { x: 100, y: 120 },
          config: {},
        },
        {
          id: 'n2',
          type: 'action.telegram.send',
          category: 'action',
          label: 'Notify',
          position: { x: 400, y: 120 },
          config: { chat_id: '123', message: 'Hi' },
          approval: { requires_approval: true, risk_level: 'medium' },
        },
      ],
      edges: [{ id: 'e1', source: 'n1', target: 'n2', condition_branch: null, label: null }],
    };

    const { nodes, edges } = definitionToFlow(def);
    expect(nodes).toHaveLength(2);
    expect(edges).toHaveLength(1);

    const rebuilt = flowToDefinition(def, nodes, edges);
    expect(rebuilt.nodes[1].config).toEqual({ chat_id: '123', message: 'Hi' });
    expect(rebuilt.nodes[1].approval?.requires_approval).toBe(true);
    expect(rebuilt.edges[0].source).toBe('n1');
    expect(rebuilt.edges[0].target).toBe('n2');
  });
});
