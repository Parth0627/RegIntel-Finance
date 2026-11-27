/**
 * Shared HTTP layer for every /v1 call.
 *
 * - The access token lives only in this module's memory (never localStorage or sessionStorage).
 * - Every request carries Authorization (when signed in) and X-Requested-With.
 * - A 401 triggers one refresh (shared between concurrent requests) and one retry; when the
 *   refresh fails the session ends cleanly.
 */

let accessToken: string | null = null;
let refreshHandler: (() => Promise<string | null>) | null = null;
let authLostHandler: (() => void) | null = null;
let refreshInFlight: Promise<string | null> | null = null;

export const setAccessToken = (token: string | null): void => {
  accessToken = token;
};

export const getAccessToken = (): string | null => accessToken;

/** The AuthProvider registers how to refresh, and what to do when the session cannot be renewed. */
export const configureAuthHandlers = (
  refresh: () => Promise<string | null>,
  onAuthLost: () => void,
): void => {
  refreshHandler = refresh;
  authLostHandler = onAuthLost;
};

export class ApiError extends Error {
  status: number;
  code: string;
  retryAfter: number | null;
  details: unknown;

  constructor(status: number, code: string, message: string, retryAfter: number | null = null, details: unknown = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
    this.details = details;
  }
}

/** Reads the shared error envelope ({data: {error_code, message, details}}) into an ApiError. */
export const toApiError = async (res: Response): Promise<ApiError> => {
  let code = `HTTP_${res.status}`;
  let message = res.statusText || 'Request failed';
  let details: unknown = null;
  try {
    const body = await res.clone().json();
    const data = body?.data ?? {};
    code = data.error_code || body?.error?.code || code;
    message = data.message || body?.error?.message || body?.detail || message;
    details = data.details ?? null;
  } catch {
    // not JSON
  }
  const header = res.headers.get('Retry-After');
  const retryAfter =
    header && !Number.isNaN(Number(header))
      ? Number(header)
      : typeof (details as any)?.retry_after_seconds === 'number'
        ? (details as any).retry_after_seconds
        : null;
  return new ApiError(res.status, code, message, retryAfter, details);
};

const isAuthEndpoint = (url: string): boolean => url.includes('/v1/auth/');

const withAuthHeaders = (init: RequestInit = {}): RequestInit => {
  const headers = new Headers(init.headers || {});
  if (accessToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  if (!headers.has('X-Requested-With')) {
    headers.set('X-Requested-With', 'XMLHttpRequest');
  }
  return { ...init, headers, credentials: init.credentials ?? 'same-origin' };
};

const refreshOnce = async (): Promise<string | null> => {
  if (!refreshHandler) return null;
  if (!refreshInFlight) {
    refreshInFlight = refreshHandler().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
};

/** fetch() with the access token, one refresh-and-retry after a 401, and a clean sign-out if that fails. */
export const authFetch = async (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
  const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
  const res = await fetch(input, withAuthHeaders(init));
  if (res.status !== 401 || isAuthEndpoint(url) || !accessToken) {
    return res;
  }
  const renewed = await refreshOnce();
  if (!renewed) {
    authLostHandler?.();
    return res;
  }
  const retryInit = withAuthHeaders({ ...init, headers: new Headers(init.headers || {}) });
  (retryInit.headers as Headers).set('Authorization', `Bearer ${renewed}`);
  const retried = await fetch(input, retryInit);
  if (retried.status === 401) authLostHandler?.();
  return retried;
};

/** JSON helper: returns the parsed body, or throws ApiError for any non-2xx answer. */
export const authJson = async <T = any>(input: RequestInfo | URL, init: RequestInit = {}): Promise<T> => {
  const headers = new Headers(init.headers || {});
  if (init.body && typeof init.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const res = await authFetch(input, { ...init, headers });
  if (!res.ok) throw await toApiError(res);
  return res.json() as Promise<T>;
};
