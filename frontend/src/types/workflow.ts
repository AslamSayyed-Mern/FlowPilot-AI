export type NodeCategory = 'trigger' | 'action' | 'condition' | 'logic' | 'ai';

export interface NodeSpec {
  id: string;
  type: string;
  category: NodeCategory;
  label: string;
  position: { x: number; y: number };
  config: Record<string, unknown>;
  retry?: { max_attempts: number; backoff_seconds: number };
  timeout_seconds?: number;
  approval?: { requires_approval: boolean; risk_level: 'low' | 'medium' | 'high'; description?: string | null };
}

export interface EdgeSpec {
  id: string;
  source: string;
  target: string;
  condition_branch?: 'true' | 'false' | null;
  label?: string | null;
}

export interface WorkflowDefinition {
  schema_version: '1.0';
  name: string;
  description: string;
  trigger: {
    type: string;
    schedule_kind?: 'hourly' | 'daily' | 'weekly' | 'cron' | null;
    cron_expr?: string | null;
    timezone?: string;
    config: Record<string, unknown>;
  };
  nodes: NodeSpec[];
  edges: EdgeSpec[];
}

export interface ValidationIssue {
  severity: 'error' | 'warning';
  node_id?: string | null;
  code: string;
  message: string;
}

export interface ValidationResult {
  valid: boolean;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
}

export interface WorkflowRecord {
  id: string;
  name: string;
  description: string | null;
  status: string;
  is_template: boolean;
  template_key: string | null;
  current_version_id: string | null;
  definition: WorkflowDefinition | null;
  created_at: string;
  updated_at: string;
}

export interface NodeTypeMeta {
  type: string;
  category: NodeCategory;
  label: string;
  description: string;
  integration?: string | null;
  requires_approval_default: boolean;
  required_config: string[];
  config_schema: Record<string, unknown>;
}

export interface AIGenerateResponse {
  definition: WorkflowDefinition;
  validation: ValidationResult;
  explanation: string;
  clarifications: string[];
}
