import { useAuthStore } from '@/store/authStore';
import { tryRefresh } from '@/services/api';
import type {
  AIGenerateResponse,
  NodeTypeMeta,
  ValidationResult,
  WorkflowDefinition,
  WorkflowRecord,
} from '@/types/workflow';

const API_BASE = import.meta.env.VITE_API_URL || '';

export async function apiFetch<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const token = useAuthStore.getState().accessToken;
  const headers = new Headers(init.headers || {});
  if (!headers.has('Content-Type') && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: 'include' });
  if (res.status === 401 && retry) {
    const ok = await tryRefresh();
    if (ok) return apiFetch<T>(path, init, false);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `Request failed (${res.status})` }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const workflowApi = {
  listNodes: () => apiFetch<NodeTypeMeta[]>('/api/nodes'),
  listTemplates: () =>
    apiFetch<Array<{ template_key: string; name: string; description: string; definition: WorkflowDefinition }>>(
      '/api/templates',
    ),
  cloneTemplate: (key: string) => apiFetch<WorkflowRecord>(`/api/templates/${key}/clone`, { method: 'POST' }),
  list: () => apiFetch<WorkflowRecord[]>('/api/workflows'),
  get: (id: string) => apiFetch<WorkflowRecord>(`/api/workflows/${id}`),
  create: (payload: { name: string; description?: string; definition: WorkflowDefinition }) =>
    apiFetch<WorkflowRecord>('/api/workflows', { method: 'POST', body: JSON.stringify(payload) }),
  update: (id: string, payload: { name?: string; description?: string; definition?: WorkflowDefinition }) =>
    apiFetch<WorkflowRecord>(`/api/workflows/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  remove: (id: string) => apiFetch<void>(`/api/workflows/${id}`, { method: 'DELETE' }),
  validate: (id: string) => apiFetch<ValidationResult>(`/api/workflows/${id}/validate`, { method: 'POST' }),
};

export const aiApi = {
  generate: (instruction: string) =>
    apiFetch<AIGenerateResponse>('/api/ai/generate', {
      method: 'POST',
      body: JSON.stringify({ instruction }),
    }),
  refine: (definition: WorkflowDefinition, instruction: string) =>
    apiFetch<AIGenerateResponse>('/api/ai/refine', {
      method: 'POST',
      body: JSON.stringify({ definition, instruction }),
    }),
  explain: (definition: WorkflowDefinition) =>
    apiFetch<{ explanation: string }>('/api/ai/explain', {
      method: 'POST',
      body: JSON.stringify({ definition }),
    }),
};
