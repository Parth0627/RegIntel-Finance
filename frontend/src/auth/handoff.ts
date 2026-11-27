/**
 * In-memory hand-off between auth screens (for example sign-up -> verify email), so an email
 * address never travels in the URL. Lost on reload by design; the screens then ask again.
 */
interface Handoff {
  email: string;
  codeSent: boolean;
}

let pending: Handoff | null = null;

export const setHandoff = (email: string, codeSent: boolean): void => {
  pending = { email, codeSent };
};

export const takeHandoff = (): Handoff | null => {
  const value = pending;
  pending = null;
  return value;
};

export const peekHandoff = (): Handoff | null => pending;

/** Where to go after sign-in: a same-site path from ?returnTo=, otherwise null. */
export const safeReturnTo = (search: string = window.location.search): string | null => {
  const value = new URLSearchParams(search).get('returnTo');
  if (!value || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/signin')) return null;
  return value;
};
