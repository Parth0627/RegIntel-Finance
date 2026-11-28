# RegIntel Finance: manual test plan

Rows are run against an isolated test API: a temporary copy of the database, the file email
backend (codes are read from the email folder), LLM keys blank and a random admin password.
The real database is never used. Run all auth rows with:

```
cd backend
PYTHONPATH=. ../.venv/Scripts/python.exe tests/manual/auth_manual_run.py
```

Browser rows (marked **UI**) are covered by `npm run test:auth-e2e` in `frontend/`.
The latest results are at the end of this file.

## Accounts and sessions (AUTH-J)

| ID | What | Steps | Expected |
|---|---|---|---|
| AUTH-J01 | Register | POST /v1/auth/register with a new email and a valid password | 202, generic "check your email" message, one verification email with a 6-digit code |
| AUTH-J02 | Verify with the right code | POST /v1/auth/verify-email with the emailed code | 200; the account is verified |
| AUTH-J03 | Sign in | POST /v1/auth/login | 200 with an access token; refresh cookie set (HttpOnly, path /v1/auth) |
| AUTH-J04 | Who am I | GET /v1/auth/me with the access token | 200, the account's email, role USER |
| AUTH-J05 | Refresh rotation and reuse detection | Refresh once, wait past the 10 s grace, replay the old cookie | First refresh 200 with a new cookie; replay 401 and the whole family is revoked (the new cookie fails too) |
| AUTH-J06 | Sign out | POST /v1/auth/logout, then refresh | Cookie cleared; refresh 401 |
| AUTH-J07 | Wrong password vs unknown email | Sign in with a wrong password, then with an unknown email | Both 401 with the same message |
| AUTH-J08 | Lockout | 5 wrong passwords, then the right one | Still refused with the same message while locked |
| AUTH-J09 | Forgot password, known email | POST /v1/auth/forgot-password | 202 generic message; reset email sent |
| AUTH-J10 | Reset with code | Verify the reset code, then POST /v1/auth/reset-password | Reset token issued; password changed |
| AUTH-J11 | Old password stops working | Sign in with the old password, then the new one | Old 401, new 200 |
| AUTH-J12 | Change password while signed in | POST /v1/auth/change-password | New tokens returned; other sessions' refresh cookies stop working |
| AUTH-J13 | Display name | PATCH /v1/auth/me | Name saved and returned by /me |
| AUTH-J14 | Delete account needs the password | DELETE /v1/auth/me with a wrong, then the right password | Wrong: 401, nothing deleted. Right: 200, account gone, sign-in fails |
| AUTH-J15 | Expired access token | Call /me with a token whose exp is in the past | 401 TOKEN_EXPIRED |
| AUTH-J16 | Session survives a reload (**UI** too) | New client with only the refresh cookie calls refresh | 200 with a fresh access token |

## Roles (ROL)

| ID | What | Steps | Expected |
|---|---|---|---|
| ROL-01 | Sign-up never makes an admin | Register with `"role": "ADMIN"` in the body, verify, sign in | /me role is USER |
| ROL-02 | Customer on an admin route | GET /v1/admin/coverage with a customer token | 403 |
| ROL-03 | No token on an admin route | GET /v1/admin/coverage | 401 |
| ROL-04 | Admin on an admin route | Seeded admin signs in, GET /v1/admin/coverage | 200 |
| ROL-05 | Token signed with another key | Forge a token with a different secret | 401 |
| ROL-06 | Edited token | Change role to ADMIN in a real token's payload without re-signing | 401 |
| ROL-07 | Customer on the review queue | GET /v1/review/items with a customer token | 403 |
| ROL-08 | Seeded admin | /me for the seeded admin | role ADMIN |
| ROL-09 | Admin is not a super-reader of user data | Admin opens a customer's portfolio id | 404 |
| ROL-10 | Public pages need no account | GET /v1/health and /v1/companies with no token | 200 |

## Security (SEC)

| ID | What | Steps | Expected |
|---|---|---|---|
| SEC-01 | CSRF header on refresh | Refresh without X-Requested-With | 403 |
| SEC-02 | CORS, unknown origin | Preflight from https://evil.example | No Access-Control-Allow-Origin |
| SEC-03 | CORS, app origin | Preflight from http://localhost:5173 | Origin echoed, credentials allowed |
| SEC-04 | Password policy | Register with a short, a common and an email-containing password | 422 WEAK_PASSWORD each time |
| SEC-05 | No account enumeration on sign-up | Register an email that already exists | Same 202 response as a new email |
| SEC-06 | Five wrong codes | Enter a wrong code 5 times, then the right one | Right code refused: the code is used up |
| SEC-07 | Expired code | Let the code expire (moved into the past), then enter it | Refused |
| SEC-08 | Resend too fast | Ask for a new code twice within the cooldown | 429 with Retry-After |
| SEC-09 | Unverified sign-in | Sign in before verifying | 403 EMAIL_NOT_VERIFIED |
| SEC-10 | Codes never logged | Search the API log for every code sent during the run | Not found |
| SEC-11 | Secrets never logged | Search the API log for the passwords and tokens used | Not found |
| SEC-12 | Refresh cookie flags | Inspect Set-Cookie on sign-in | HttpOnly; SameSite=Lax; Path=/v1/auth |
| SEC-13 | Other user's portfolio | User B opens, orders on, exports, debriefs and deletes A's portfolio | 404 every time; A's data unchanged |
| SEC-14 | Other user's chat | User B reads, renames, deletes and rates A's chat | 404 every time; A's chat unchanged |
| SEC-15 | Client-supplied owner ignored | Create a portfolio with owner_session_id / owner_user_id in the body; chat with user_id | Owner is the signed-in account |
| SEC-16 | Per-user AI cap | Send chat messages past CHAT_PER_USER_PER_HOUR | 429 with "You've used your N chat messages this hour. Try again in M minutes." |
| SEC-17 | Sign-in rate limit per IP | Burst of sign-ins past RATE_LOGIN_PER_IP_PER_MIN | 429 |

## Portfolio API (M4-API)

| ID | What | Steps | Expected |
|---|---|---|---|
| M4-API-05 | Owner-only portfolio lifecycle | Create, quote, preview, buy, export ledger, list; another user tries the same id | Owner: cash = start − cost − fees, holding present, ledger export matches. Other user: 404 |

## Email codes and lifecycle (AUTH-X)

| ID | What | Steps | Expected |
|---|---|---|---|
| AUTH-X01 | Register then verify with the right code | Register, read the code, verify, sign in | Verified; sign-in 200 |
| AUTH-X02 | Wrong code five times | 5 wrong codes | Each refused; the 6th try with the right code also refused (new code needed) |
| AUTH-X03 | Expired code | Code moved past its expiry, then entered | Refused; a resent code works |
| AUTH-X04 | Resend too fast | Two resends back to back | Second: 429 with Retry-After |
| AUTH-X05 | Unverified sign-in blocked | Sign in before verifying | 403 EMAIL_NOT_VERIFIED |
| AUTH-X06 | Forgot password, unknown email | Forgot-password for an address with no account | Same 202 message as a real account; no email sent |
| AUTH-X07 | Reset revokes old sessions | Sign in on two clients, reset the password | Both old refresh cookies stop working |
| AUTH-X08 | Two tabs refresh at once | Two clients with the same cookie refresh at the same moment | Both 200; neither is signed out |
| AUTH-X09 | No admin from sign-up | Sign-up body with role ADMIN | Account is USER |
| AUTH-X10 | Deleting my account removes my data | User with a portfolio, an order and a chat deletes the account | Every owned row gone (portfolio, orders, ledger, holdings, snapshots, debriefs, chats, messages); other users untouched |

## Latest results

- **AUTH-5, 2026-11-27:** 54 of 54 rows passed on the isolated test API. Evidence per row:
  [docs/manual-runs/auth5-20261127.md](manual-runs/auth5-20261127.md). Browser flows (sign-up,
  code, sign-in, reload, sign-out, reset, roles, sign-in prompts): `npm run test:auth-e2e`, 6 of 6.
