/**
 * Admin API authorisation (transition shim).
 *
 * The backend no longer accepts a shared admin token: every /v1/admin and /v1/review route
 * requires a signed-in ADMIN account (JWT access token). The frontend auth stage replaces this
 * file with the real access token; until then admin calls carry no credentials and the
 * backend answers 401. No token value lives in the frontend bundle.
 */
export const ADMIN_TOKEN = '';

export const adminAuthHeaders = (): Record<string, string> => ({});
