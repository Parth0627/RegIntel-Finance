/**
 * Admin API authorisation for the demo build.
 *
 * The backend checks a shared admin token (settings.ADMIN_TOKEN) on every /v1/admin route.
 * Until real sign-in (JWT) replaces it, every admin call takes the token from here:
 * VITE_ADMIN_TOKEN when set, otherwise the backend's development default.
 */
const DEV_DEFAULT_ADMIN_TOKEN = 'regintel_admin_secret_token_2026';

export const ADMIN_TOKEN: string =
  ((import.meta as any).env?.VITE_ADMIN_TOKEN as string | undefined) || DEV_DEFAULT_ADMIN_TOKEN;

export const adminAuthHeaders = (): Record<string, string> => ({ Authorization: `Bearer ${ADMIN_TOKEN}` });
