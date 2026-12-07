export type Department = 'public' | 'finance' | 'sales' | 'engineering';
export type Role = 'admin' | 'finance' | 'sales' | 'engineering';
export type Provider = 'local-grounded' | 'openai' | 'anthropic' | 'gemini';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  allowed_departments: Department[];
  is_active: boolean;
}

export interface DemoAccount {
  email: string;
  full_name: string;
  role: Role;
  allowed_departments: Department[];
}

export interface AuthSession {
  user: User;
  demo_mode: boolean;
  demo_accounts: DemoAccount[];
}

export interface DocumentItem {
  id: string;
  title: string;
  filename: string;
  content_type: string;
  department: Department;
  file_size_bytes: number;
  chunk_count: number;
  created_at: string;
}

export interface Citation {
  index: number;
  chunk_id: string;
  document_id: string;
  document_title: string;
  filename: string;
  department: Department;
  section_label: string;
  page_number: number | null;
  excerpt: string;
  relevance_score: number;
  vector_similarity: number;
  fts_rank: number;
}

export interface QueryResult {
  query: string;
  answer: string;
  status: 'answered' | 'refused_no_context';
  refusal_reason: string | null;
  citations: Citation[];
  provider: string;
  model_name: string;
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  allowed_departments: Department[];
}

export interface ProviderOption {
  provider: Provider;
  label: string;
  configured: boolean;
  models: string[];
  note: string;
}

export interface LLMConfig {
  provider: Provider;
  model_name: string;
  temperature: number;
  max_tokens: number;
  relevance_threshold: number;
  updated_by: string | null;
  updated_at: string;
  available_providers: ProviderOption[];
}

export interface BudgetLimit {
  id: string;
  scope_type: 'role' | 'user';
  scope_value: string;
  monthly_token_limit: number;
  monthly_usd_limit: number;
  current_month_tokens: number;
  current_month_usd: number;
  updated_at: string;
}

export interface DepartmentUsage {
  role: string;
  queries: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface UsageOverview {
  total_queries: number;
  answered_queries: number;
  refused_queries: number;
  blocked_queries: number;
  refusal_rate: number;
  avg_latency_ms: number;
  total_tokens: number;
  estimated_cost_usd: number;
  by_role: DepartmentUsage[];
}

export interface AuditLogItem {
  id: string;
  created_at: string;
  user_email: string;
  role: string;
  source: string;
  query_text: string;
  status: 'answered' | 'refused_no_context' | 'blocked_budget';
  cited_documents: string[];
  provider: string;
  model_name: string;
  latency_ms: number;
  total_tokens: number;
  estimated_cost_usd: number;
  detail: string | null;
}

export interface AuditLogPage {
  total: number;
  items: AuditLogItem[];
}

export interface MCPKey {
  id: string;
  name: string;
  key_prefix: string;
  allowed_departments: Department[];
  is_revoked: boolean;
  created_by_email: string;
  created_at: string;
  last_used_at: string | null;
}

export interface MCPKeyCreated extends MCPKey {
  api_key: string;
}
