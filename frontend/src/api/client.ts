import type {
  AuditLogPage,
  AuthSession,
  BudgetLimit,
  DemoAccount,
  Department,
  DocumentItem,
  LLMConfig,
  MCPKey,
  MCPKeyCreated,
  Provider,
  QueryResult,
  UsageOverview,
} from '../types';

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (!(init.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  const resp = await fetch(path, {
    credentials: 'include',
    ...init,
    headers: {
      ...headers,
      ...(init.headers as Record<string, string> | undefined),
    },
  });

  if (resp.status === 204) {
    return undefined as T;
  }

  const contentType = resp.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await resp.json()
    : await resp.text();

  if (!resp.ok) {
    const detail =
      typeof data === 'object' && data !== null && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : `Request failed (${resp.status})`;
    throw new ApiError(resp.status, detail);
  }
  return data as T;
}

export const api = {
  // Auth
  getAuthConfig: () =>
    request<{ demo_mode: boolean; demo_accounts: DemoAccount[] }>('/api/auth/config'),
  getMe: () => request<AuthSession>('/api/auth/me'),
  login: (email: string, password: string) =>
    request<AuthSession>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  demoSwitch: (email: string) =>
    request<AuthSession>('/api/auth/demo-switch', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  logout: () =>
    request<{ status: string }>('/api/auth/logout', { method: 'POST' }),

  // Query
  ask: (query: string, top_k = 5) =>
    request<QueryResult>('/api/query', {
      method: 'POST',
      body: JSON.stringify({ query, top_k }),
    }),

  // Documents
  listDocuments: () => request<DocumentItem[]>('/api/documents'),
  uploadDocument: (file: File, department: Department, title?: string) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('department', department);
    if (title?.trim()) {
      fd.append('title', title.trim());
    }
    return request<DocumentItem>('/api/documents', {
      method: 'POST',
      body: fd,
    });
  },
  deleteDocument: (id: string) =>
    request<void>(`/api/documents/${id}`, { method: 'DELETE' }),

  // Admin: LLM Config
  getLLMConfig: () => request<LLMConfig>('/api/admin/llm-config'),
  updateLLMConfig: (payload: {
    provider: Provider;
    model_name: string;
    temperature: number;
    max_tokens: number;
    relevance_threshold: number;
  }) =>
    request<LLMConfig>('/api/admin/llm-config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  // Admin: Budgets & Usage
  listBudgets: () => request<BudgetLimit[]>('/api/admin/budgets'),
  upsertBudget: (payload: {
    scope_type: 'role' | 'user';
    scope_value: string;
    monthly_token_limit: number;
    monthly_usd_limit: number;
  }) =>
    request<BudgetLimit>('/api/admin/budgets', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getUsageOverview: () => request<UsageOverview>('/api/admin/usage'),

  // Admin: Audit Logs
  listAuditLogs: (params: {
    status?: string;
    role?: string;
    source?: string;
    q?: string;
    limit?: number;
    offset?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params.status) sp.set('status', params.status);
    if (params.role) sp.set('role', params.role);
    if (params.source) sp.set('source', params.source);
    if (params.q) sp.set('q', params.q);
    if (params.limit) sp.set('limit', String(params.limit));
    if (params.offset) sp.set('offset', String(params.offset));
    const qs = sp.toString();
    return request<AuditLogPage>(`/api/admin/audit-logs${qs ? `?${qs}` : ''}`);
  },

  // Admin: MCP API Keys
  listMCPKeys: () => request<MCPKey[]>('/api/admin/mcp-keys'),
  createMCPKey: (name: string, allowed_departments: Department[]) =>
    request<MCPKeyCreated>('/api/admin/mcp-keys', {
      method: 'POST',
      body: JSON.stringify({ name, allowed_departments }),
    }),
  revokeMCPKey: (id: string) =>
    request<MCPKey>(`/api/admin/mcp-keys/${id}/revoke`, { method: 'POST' }),
};
