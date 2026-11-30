export type Dashboard = {
  kpis: { id: string; label: string; formatted: string; delta: string }[];
  approvals: { id: string; title: string; affected_users: number; budget: number; evidence_tier: string; status: string }[];
  campaigns: { id: string; name: string; status: string; goal: string; expected_lift: string }[];
};

declare const process: { env: Record<string, string | undefined> };
declare const __DEV__: boolean;

function normalizeApiBase(value: string | undefined): string {
  const raw = value?.trim().replace(/\/+$/, "") ?? "";
  if (!raw) {
    if (__DEV__) {
      // Simulator-friendly fallback only. Physical devices must set the LAN/API
      // address explicitly because 127.0.0.1 points back to the phone itself.
      return "http://127.0.0.1:8765";
    }
    throw new Error("EXPO_PUBLIC_GROWTHEVO_API is required outside development");
  }
  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error("EXPO_PUBLIC_GROWTHEVO_API must be an absolute http(s) URL");
  }
  if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname) {
    throw new Error("EXPO_PUBLIC_GROWTHEVO_API must be an absolute http(s) URL");
  }
  if (parsed.username || parsed.password || parsed.search || parsed.hash) {
    throw new Error("EXPO_PUBLIC_GROWTHEVO_API must not contain credentials, query strings, or fragments");
  }
  if (!__DEV__ && parsed.protocol !== 'https:') {
    throw new Error("production mobile builds require an HTTPS GrowthEvo API");
  }
  return raw;
}

const configuredBase = process.env.EXPO_PUBLIC_GROWTHEVO_API;
const base = normalizeApiBase(configuredBase);
const REQUEST_TIMEOUT_MS = 10_000;
let sessionAccessToken: string | null = null;

// Optional externally obtained short-lived OIDC access token; memory only.
export function setSessionAccessToken(value: string | null): void {
  const next = value?.trim() || null;
  if (next && (!base.startsWith("https://") || /\s/.test(next) || next.length > 16384)) {
    throw new Error("访问令牌仅允许通过 HTTPS API 使用，且不能包含空白字符");
  }
  sessionAccessToken = next;
}

export function getApiBase(): string {
  return base;
}

export function isSimulatorFallback(): boolean {
  return __DEV__ && !configuredBase?.trim();
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = REQUEST_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const upstream = init?.signal;
  const abortFromUpstream = () => controller.abort();
  if (upstream) {
    if (upstream.aborted) controller.abort();
    else upstream.addEventListener("abort", abortFromUpstream, { once: true });
  }
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = new Headers(init?.headers ?? {});
    if (!headers.has("Accept")) headers.set("Accept", "application/json");
    if (sessionAccessToken) headers.set("Authorization", "Bearer " + sessionAccessToken);
    if (typeof init?.body === "string" && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    const response = await fetch(`${base}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
    if (!response.ok) {
      const detail = (await response.text()).slice(0, 600);
      throw new Error(`GrowthEvo API ${response.status}: ${detail}`);
    }
    return await response.json() as T;
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      const reason = upstream?.aborted ? "cancelled" : `timed out after ${timeoutMs}ms`;
      throw new Error(`GrowthEvo API request ${reason}`);
    }
    throw error;
  } finally {
    clearTimeout(timeout);
    if (upstream) upstream.removeEventListener("abort", abortFromUpstream);
  }
}

export function getDashboard(): Promise<Dashboard> {
  return request<Dashboard>("/api/dashboard");
}

export function approve(
  id: string,
  decision: "approve_5" | "approve_25" | "reject",
): Promise<Record<string, unknown>> {
  return request(`/api/approvals/${encodeURIComponent(id)}/decision`, {
    method: "POST",
    body: JSON.stringify({ decision, note: "Reviewed from GrowthEvo Mobile" }),
  });
}


export type Customer = {
  customer_id: string; attributes: Record<string, string | number | boolean>;
  consent: boolean; synthetic: boolean; created_at: string; updated_at?: string;
};
export type CustomerDirectory = {
  items: Customer[]; matched: number; offset: number; limit: number; read_only: boolean;
  counts: { total: number; authorized: number; observed: number; synthetic: number };
};
export type GrowthRecord = Record<string, unknown>;
export type CustomerProfile = {
  customer: Customer; revision: string; as_of: string; feature_version: string;
  events: GrowthRecord[]; segments: string[]; experiments: GrowthRecord[];
  exposures: GrowthRecord[]; decisions: GrowthRecord[]; personalization_exposures: GrowthRecord[];
  jobs: GrowthRecord[]; deliveries: GrowthRecord[]; identities: GrowthRecord[];
  behavior_tags: string[];
  behavior_features: { last_event_at: string | null; events_7d: number; events_30d: number; purchase_events_30d: number };
  activity_series: { date: string; events: number; purchases: number }[];
  value_features: {
    lifecycle: string; recency_days: number | null; purchase_events_90d: number;
    amount_records_90d: number; missing_amount_records_90d: number; amount_status: string;
    recorded_amounts_90d: { currency: string; amount: string }[];
  };
};
export type GrowthSegment = { segment_id: string; name: string };
export function getCustomerDirectory(query: { q: string; origin: "all" | "observed" | "synthetic"; consent?: boolean; offset: number; limit: number }, signal?: AbortSignal) {
  const params = new URLSearchParams({ q: query.q, origin: query.origin, offset: String(query.offset), limit: String(query.limit) });
  if (query.consent !== undefined) params.set("consent", String(query.consent));
  return request<CustomerDirectory>("/api/growth/customer-directory?" + params.toString(), { signal });
}
export function getCustomerProfile(id: string, signal?: AbortSignal) {
  return request<CustomerProfile>("/api/growth/customers/" + encodeURIComponent(id), { signal });
}
export function getGrowthSegments(signal?: AbortSignal) {
  return request<GrowthSegment[]>("/api/growth/segments", { signal });
}
export function createCustomer(customer_id: string, attributes: Customer["attributes"], consent: boolean) {
  return request<Customer>("/api/growth/customers", { method: "POST", body: JSON.stringify({ customer_id, attributes, consent }) });
}
export function updateCustomer(id: string, attributes: Customer["attributes"], consent: boolean, expected_revision: string) {
  return request<Customer>("/api/growth/customers/" + encodeURIComponent(id) + "/update", {
    method: "POST", body: JSON.stringify({ attributes, consent, expected_revision }),
  });
}

export type AgentStep = {
  tool: string; outcome: string; effect?: string; section?: string;
  navigation?: string; ui_command?: string; ui_confirmation?: string;
  draft?: { id: string; status: string };
};
export type AgentEvent = { sequence: number; type: string; at: number; status: string; tool_calls: number };
export type AgentSummary = {
  run_id: string; status: string; tool_calls: number; durability: string;
  resumable: boolean; has_draft_write: boolean; started_at: number | null; updated_at: number | null;
};
export type AgentRun = {
  run_id?: string; status: string; message: string; steps: AgentStep[]; tool_calls?: number;
  durability: string; resumable?: boolean; has_draft_write?: boolean;
  ui_actions?: { step_index: number; kind: string; target: string; status?: string }[];
};
export type AgentProgress = {
  run_id: string; status: string; tool_calls: number; steps: AgentStep[];
  resumable: boolean; durability: string; event_count: number; last_event: AgentEvent | null;
};
export type AgentDirectory = { items: AgentSummary[]; mode: "demo" | "api"; durability: string; limit: number };
export type AgentPlan = {
  run_id?: string; artifacts?: { type: string; title?: string }[];
  claims?: { type: string; text?: string }[];
  next_gate?: string; planner_audit?: { accepted?: boolean; used_llm?: boolean; reason?: string };
};
export type AgentPlanInput = { goal: string; primary_metric: string; budget_limit: number | null; guardrails: string[] };
export function getAgentDirectory(signal?: AbortSignal) {
  return request<AgentDirectory>("/api/agent/runs?limit=30", {signal});
}
export function getAgentRequestId(signal?: AbortSignal) {
  return request<{request_id: string}>("/api/agent/request-id", {method:"POST", signal});
}
export function getAgentRun(id: string, signal?: AbortSignal) {
  return request<AgentRun>("/api/agent/runs/"+encodeURIComponent(id), {signal});
}
export function getAgentEvents(id: string, signal?: AbortSignal) {
  return request<AgentEvent[]>("/api/agent/runs/"+encodeURIComponent(id)+"/events", {signal});
}
export function getAgentProgress(id: string, signal?: AbortSignal) {
  return request<AgentProgress>("/api/agent/runs/"+encodeURIComponent(id)+"/progress", {signal});
}
export function runAgent(goal: string, request_id: string, allow_draft_writes: boolean, signal?: AbortSignal) {
  return request<AgentRun>("/api/agent/run", {method:"POST",body:JSON.stringify({goal,request_id,allow_draft_writes}),signal},90_000);
}
export function resumeAgent(id: string, allow_draft_writes: boolean, signal?: AbortSignal) {
  return request<AgentRun>("/api/agent/runs/"+encodeURIComponent(id)+"/resume", {method:"POST",body:JSON.stringify({allow_draft_writes}),signal},90_000);
}
export function cancelAgent(id: string, signal?: AbortSignal) {
  return request<AgentRun>("/api/agent/runs/"+encodeURIComponent(id)+"/cancel", {method:"POST",signal});
}
export function planAgent(input: AgentPlanInput, signal?: AbortSignal) {
  return request<AgentPlan>("/api/agent/plan", {method:"POST",body:JSON.stringify(input),signal},30_000);
}
export function getAgentTools(signal?: AbortSignal) {
  return request<{name:string;effect:string;description?:string}[]>("/api/agent/tools", {signal});
}
