import { keepPreviousData, type Query, QueryClient, useMutation, useQuery, type UseQueryOptions } from "@tanstack/react-query";
import { toast } from "sonner";

export type ZoneSlug = "standard" | "pro" | "vip";
export type LiveStatus = "free" | "occupied" | "reserved" | "maintenance";
export type ManualStatus = "available" | "occupied" | "maintenance";
export type Phase = "upcoming" | "active" | "completed" | "cancelled";

export interface User {
  id: number;
  email: string;
  name: string;
  phone: string | null;
  avatar: number;
  role: "user" | "admin";
  is_active: boolean;
  created_at: string;
}
export interface AdminUser extends User {
  bookings_count: number;
}
export interface UserStats {
  total_bookings: number;
  active_bookings: number;
  hours_played: number;
  total_spent: number;
  favorite_zone: string | null;
}
export interface Zone {
  id: number;
  slug: ZoneSlug;
  name: string;
  description: string;
  price_per_hour: number;
}
export interface Computer {
  id: number;
  label: string;
  cpu: string;
  gpu: string;
  ram_gb: number;
  monitor_hz: number;
  status: ManualStatus;
  zone: Zone;
  live_status: LiveStatus;
  live_until: string | null;
  slot_available: boolean | null;
}
export interface Booking {
  id: number;
  computer_id: number;
  computer_label: string;
  zone_slug: ZoneSlug;
  zone_name: string;
  start_at: string;
  end_at: string;
  hours: number;
  price_per_hour: number;
  total_price: number;
  payment: "demo_card" | "demo_cash";
  phase: Phase;
  created_at: string;
}
export interface AdminBooking extends Booking {
  user_id: number;
  user_name: string;
  user_email: string;
}
export interface Game {
  id: number;
  slug: string;
  title: string;
  category: string;
  genre: string;
  description: string;
  recommended_zone: ZoneSlug;
  is_popular: boolean;
}
export interface ClubStats {
  total: number;
  free: number;
  occupied: number;
  reserved: number;
  maintenance: number;
  active_bookings: number;
}
export interface AdminStats {
  period_days: number;
  visits: number;
  unique_visitors: number;
  revenue: number;
  cancelled: number;
  series: { period: string; visits: number; revenue: number; hours: number }[];
  zones: { slug: ZoneSlug; name: string; bookings: number; hours: number; revenue: number; load_percent: number }[];
  top_computers: { label: string; zone_slug: ZoneSlug; bookings: number; hours: number }[];
}
export interface AuditItem {
  id: number;
  admin_email: string;
  action: string;
  details: string;
  created_at: string;
}

export interface HttpCheck {
  method: string;
  endpoint: string;
  expected: number;
  actual: number;
  ms: number;
}
export interface TestCase {
  category: string;
  name: string;
  title: string;
  outcome: "passed" | "failed" | "skipped";
  seconds: number;
  http: HttpCheck[];
  message: string | null;
}
export interface LoadPoint {
  t: number;
  users: number;
  rps: number;
  median: number;
  p95: number;
  cpu: number | null;
  ram: number | null;
}
export interface LoadStage {
  users: number;
  seconds: number;
  requests: number;
  failures: number;
  error_percent: number;
  avg_ms: number;
  median_ms: number;
  p95_ms: number;
  max_ms: number;
  rps: number;
  throughput_kbs: number;
  cpu_avg: number;
  cpu_max: number;
  ram_avg: number;
  ram_max: number;
  passed: boolean;
  endpoints: { name: string; requests: number; failures: number; avg_ms: number; p95_ms: number }[];
  series: LoadPoint[];
}
export interface TestCategory {
  id: string;
  title: string;
  total: number;
  passed: number;
  failed: number;
  seconds: number;
  run_at: string | null;
}
export type Evidence = "done" | "partial" | "failed" | "missing";
export interface Criterion {
  number: number;
  title: string;
  max_points: number;
  status: Evidence;
  evidence: string;
}
export interface QaSummary {
  tests: {
    total: number;
    passed: number;
    failed: number;
    skipped: number;
    pass_rate: number | null;
    categories: TestCategory[];
  };
  cases: TestCase[];
  coverage: {
    total: number;
    business: number;
    files: { file: string; statements: number; covered: number; percent: number }[];
  } | null;
  bandit: {
    lines: number;
    suppressed: number;
    high: number;
    medium: number;
    low: number;
    issues: { id: string; severity: string; text: string; file: string; line: number }[];
  } | null;
  load: LoadStage[];
  load_limits: { p95_ms: number; error_percent: number };
  avg_response_ms: number | null;
  ci: {
    workflow: boolean;
    connected: boolean;
    repository: string | null;
    last_run: { status: string; conclusion: string; url: string; createdAt: string } | null;
  };
  criteria: Criterion[];
  warnings: string[];
}
export interface QaTask {
  id: string;
  title: string;
  description: string;
  estimate: string;
}
export interface QaRun {
  id: string;
  task: string;
  title: string;
  status: "passed" | "failed" | "cancelled" | "error";
  started_at: string;
  seconds: number;
  error: string | null;
  total: number;
  passed: number;
  failed: number;
  load: { users: number; p95_ms: number; rps: number; error_percent: number; passed: boolean }[];
}
export interface QaState {
  busy: boolean;
  task: string | null;
  started_at: string | null;
  log: string[];
  last_id: string | null;
  last_status: QaRun["status"] | null;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Серверге қосылу мүмкін болмады. Backend іске қосылғанын тексеріңіз");
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const fields = Object.fromEntries(
      ((data?.errors ?? []) as { field: string; message: string }[]).map((e) => [e.field, e.message]),
    );
    throw new ApiError(response.status, data?.detail ?? "Сервер жауап бермеді", fields);
  }
  return data as T;
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
});

interface ApiOptions<T> {
  enabled?: boolean;
  /** Сүзгі өзгергенде жаңа жауап келгенше бұрынғы дерек экранда қалады. */
  keepPrevious?: boolean;
  refetchInterval?: number | ((query: Query<T, ApiError>) => number);
}

export function useApi<T>(path: string, { keepPrevious, ...options }: ApiOptions<T> = {}) {
  return useQuery<T, ApiError>({
    queryKey: [path],
    queryFn: () => api<T>(path),
    placeholderData: keepPrevious ? (keepPreviousData as UseQueryOptions<T, ApiError>["placeholderData"]) : undefined,
    ...options,
  });
}

export function useSession() {
  const query = useQuery<User | null, ApiError>({
    queryKey: ["/me"],
    staleTime: 60_000,
    queryFn: () =>
      api<User>("/me").catch((error: ApiError) => {
        if (error.status === 401 || error.status === 403) return null;
        throw error;
      }),
  });
  return { user: query.data ?? null, loading: query.isPending, error: query.error, retry: query.refetch };
}

/** Өзгерту сұранысы: сәтті болса барлық деректер жаңарады, қате болса хабарлама шығады. */
export function useAction<V, R = unknown>(
  run: (variables: V) => Promise<R>,
  options: { success?: string | ((result: R) => string); onSuccess?: (result: R) => void; silent?: boolean } = {},
) {
  return useMutation<R, ApiError, V>({
    mutationFn: run,
    onSuccess: (result) => {
      void queryClient.invalidateQueries();
      const text = typeof options.success === "function" ? options.success(result) : options.success;
      if (text) toast.success(text);
      options.onSuccess?.(result);
    },
    onError: (error) => {
      // Қайшылық болса, экрандағы дерек ескірген
      if (error.status === 409) void queryClient.invalidateQueries();
      if (!options.silent) toast.error(error.message);
    },
  });
}
