# Email setup (verification and password-reset codes)

RegIntel Finance sends four kinds of email:
- a sign-up verification code
- a password-reset code
- a "your password was changed" notice
- an "account already exists" notice, sent when someone tries to sign up with a registered address

No code is sent at ordinary sign-in.

The templates are in `backend/app/emails/`, and the sending code is in `backend/app/services/email/`.

## Choose a backend

| `EMAIL_BACKEND` | Use | Notes |
|---|---|---|
| `console` | Local development | Prints each email, code included, in the API window. **Refused in production.** |
| `smtp` | Real email | Brevo or Gmail, set up below. |
| `memory` | Automated tests | Messages stay in memory. |
| `file` | Browser and manual tests | Writes each email as JSON into `EMAIL_FILE_DIR`; the test runners read codes from there. **Refused in production.** |

If `EMAIL_BACKEND` is empty, development uses `console` and every other environment uses `smtp`.

## Variables (put real values in your local `.env` only, never in git)

| Variable | Example | Meaning |
|---|---|---|
| `EMAIL_BACKEND` | `smtp` | See above |
| `SMTP_HOST` | `smtp-relay.brevo.com` | SMTP server |
| `SMTP_PORT` | `587` | Port for STARTTLS |
| `SMTP_STARTTLS` | `true` | Upgrade the connection to TLS (keep it on) |
| `SMTP_USER` | your SMTP login | Login name for the SMTP server |
| `SMTP_PASSWORD` | your SMTP key or app password | Never your normal account password |
| `MAIL_FROM` | `RegIntel Finance <you@yourdomain>` | Must be a sender you have verified |
| `OTP_PEPPER` | 48+ random characters | Secret key for hashing codes; generate it as shown below |

Generate `OTP_PEPPER` (and `JWT_SECRET`) with:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The API reads `.env` from the folder you start it in: start it from `backend/` and it reads `backend/.env`.

## Option A: Brevo (recommended)

1. Create a free account at brevo.com.
2. **Verify a sender.** In Brevo, open Senders, Domains & Dedicated IPs, then Senders, and add the address you'll send from. Brevo emails that address a confirmation link; click it.
3. **Create an SMTP key.** Open SMTP & API, then SMTP, and choose "Generate a new SMTP key". Copy the key immediately: Brevo shows it once.
4. **Fill in `.env`:**
   - `SMTP_HOST=smtp-relay.brevo.com`
   - `SMTP_PORT=587`
   - `SMTP_STARTTLS=true`
   - `SMTP_USER`: the SMTP login shown on that page (an address ending in `@smtp-brevo.com`)
   - `SMTP_PASSWORD`: the key you just created
   - `MAIL_FROM`: your verified sender
5. Restart the API.

**Free plan:** 300 emails per day. Brevo adds a small footer to free-plan emails.

## Option B: Gmail with an app password (backup)

Use a separate Gmail account for the project, not your personal one.

1. Turn on 2-Step Verification for that Google account (an app password needs it).
2. Go to Google Account, then Security, then App passwords. Create one called "RegIntel" and copy the 16-character password.
3. **Fill in `.env`:**
   - `SMTP_HOST=smtp.gmail.com`
   - `SMTP_PORT=587`
   - `SMTP_STARTTLS=true`
   - `SMTP_USER`: the full Gmail address
   - `SMTP_PASSWORD`: the app password
   - `MAIL_FROM`: the same Gmail address
4. Restart the API.

**Limit:** about 500 emails per day for a normal Gmail account. Google may pause sending if it sees bursts.

## Deliverability checklist

Do this once after setting up SMTP, and again after changing the sender:

- [ ] Send a test sign-up to a **Gmail** address. Check Inbox, Promotions and Spam.
- [ ] Repeat with an **Outlook or Hotmail** address. Check Inbox and Junk.
- [ ] Repeat with your **college address**. University filters are often strict; ask IT to allow the sender if it lands in quarantine.
- [ ] If a message lands in spam, mark it "Not spam" and add the sender to your contacts. For your own domain, also set up SPF and DKIM; Brevo shows the DNS records to add.
- [ ] Check that the code arrives within a minute, shows the 10-minute expiry, and has no links.
- [ ] Watch your daily limit (Brevo 300, Gmail about 500). Each sign-up or reset sends one email.

## Safety rules built into the code

- **Codes:** 6 digits, valid for 10 minutes, single use. Five wrong tries cancel a code, and only an HMAC of it is stored.
- **Sending limits:** one code per address per 60 seconds, 5 per address per hour, and 20 per IP per hour.
- **No account disclosure:** responses never reveal whether an address has an account.
- **Mail server problems:** email is sent after the response, so a slow or failing mail server never delays or shows up for the user. Failures are logged with a masked address (`a***@gmail.com`) and never the code.
- **Console backend in production:** the API refuses to start.

## Testing without real email

- `npm run test:auth-e2e` (frontend) and `backend/tests/manual/auth_manual_run.py` start their own
  throwaway API with `EMAIL_BACKEND=file` and a temporary folder, read the codes from the files,
  and delete everything afterwards. No real email is sent.
- Codes, passwords and tokens never reach the API log; the manual run checks this (SEC-10, SEC-11).

## First real send

After you put the SMTP values in your local `.env`, do one test send to your own address
before inviting anyone. Nothing in the test suites sends real email.
