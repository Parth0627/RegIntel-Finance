/**
 * Runs the auth browser tests against an isolated test API, never the real database.
 *
 *  1. Copies data/regintel.db into a new temporary folder (SQLite online backup; the original is
 *     only read) and migrates the copy.
 *  2. Seeds an admin account with a random password that exists only in this process's memory.
 *  3. Starts the API on 127.0.0.1:8001 (EMAIL_BACKEND=file, LLM keys blank) and a Vite dev server
 *     on localhost:5174 that proxies /v1 there.
 *  4. Runs e2e/auth-roles.spec.ts, then stops both servers and deletes the temporary folder.
 *
 * Usage (from frontend/):  node e2e/run-auth-e2e.mjs [extra playwright args]
 */
import { spawn, spawnSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const frontend = path.resolve(here, '..');
const repo = path.resolve(frontend, '..');
const backend = path.join(repo, 'backend');
const python = path.join(repo, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const API_PORT = 8001;
const WEB_PORT = 5174;

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'regintel-auth-e2e-'));
const dbPath = path.join(tmp, 'regintel.db').replace(/\\/g, '/');
const mailDir = path.join(tmp, 'mail');
fs.mkdirSync(mailDir);

const adminEmail = 'admin.e2e@example.com';
const adminPassword = `E2e-${randomBytes(12).toString('base64url')}`;

const apiEnv = {
  ...process.env,
  PYTHONPATH: '.',
  ENVIRONMENT: 'test',
  DATABASE_URL: `sqlite+aiosqlite:///${dbPath}`,
  DATABASE_SYNC_URL: `sqlite:///${dbPath}`,
  JWT_SECRET: randomBytes(48).toString('hex'),
  OTP_PEPPER: randomBytes(32).toString('hex'),
  EMAIL_BACKEND: 'file',
  EMAIL_FILE_DIR: mailDir,
  AUTH_COOKIE_SECURE: 'false',
  CORS_ALLOWED_ORIGINS: `http://localhost:${WEB_PORT},http://127.0.0.1:${WEB_PORT}`,
  SEED_ADMIN_EMAIL: adminEmail,
  SEED_ADMIN_PASSWORD: adminPassword,
  // Never call an LLM from tests
  GROQ_API_KEY: '',
  GEMINI_API_KEY: '',
  M3_LLM_PARAPHRASE_ENABLED: 'false',
  // Many sign-ins and codes from one test machine
  RATE_LOGIN_PER_IP_PER_MIN: '500',
  RATE_REGISTER_PER_IP_PER_HOUR: '500',
  OTP_SENDS_PER_IP_PER_HOUR: '500',
  OTP_SENDS_PER_EMAIL_PER_HOUR: '50',
  OTP_RESEND_COOLDOWN_SECONDS: '0',
};

const children = [];

const run = (label, cmd, args, opts) => {
  const res = spawnSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], ...opts });
  if (res.status !== 0) {
    // stderr only: the seed script prints demo passwords on stdout, which must not be shown
    console.error(`${label} failed:\n${res.stderr?.toString() || ''}`);
    throw new Error(`${label} failed`);
  }
  console.log(`${label}: ok`);
};

const start = (label, cmd, args, opts) => {
  const log = fs.openSync(path.join(tmp, `${label}.log`), 'w');
  const child = spawn(cmd, args, { stdio: ['ignore', log, log], shell: false, ...opts });
  children.push(child);
  return child;
};

const waitFor = async (url, label) => {
  for (let i = 0; i < 120; i++) {
    try {
      const res = await fetch(url);
      if (res.status < 500) return;
    } catch {
      /* not up yet */
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`${label} did not start (${url})`);
};

const stopAll = () => {
  for (const child of children) {
    if (child.exitCode !== null) continue;
    if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
    else child.kill('SIGTERM');
  }
};

let exitCode = 1;
try {
  const liveDb = path.join(repo, 'data', 'regintel.db');
  run('Copy database', python, [
    '-c',
    'import sqlite3,sys; s=sqlite3.connect("file:"+sys.argv[1]+"?mode=ro", uri=True); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close(); s.close()',
    liveDb,
    dbPath,
  ]);
  run('Migrate copy', python, ['-m', 'alembic', 'upgrade', 'head'], { cwd: backend, env: apiEnv });
  run('Seed accounts', python, ['-m', 'app.scripts.seed_users'], { cwd: backend, env: apiEnv });

  start('api', python, ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(API_PORT)], {
    cwd: backend,
    env: apiEnv,
  });
  await waitFor(`http://127.0.0.1:${API_PORT}/v1/health`, 'Test API');
  console.log(`Test API: http://127.0.0.1:${API_PORT}`);

  const viteBin = path.join(frontend, 'node_modules', 'vite', 'bin', 'vite.js');
  start('web', process.execPath, [viteBin, '--port', String(WEB_PORT), '--strictPort', '--host', 'localhost'], {
    cwd: frontend,
    env: { ...process.env, VITE_API_TARGET: `http://127.0.0.1:${API_PORT}` },
  });
  await waitFor(`http://localhost:${WEB_PORT}/`, 'Vite');
  console.log(`Web: http://localhost:${WEB_PORT}`);

  const playwrightCli = path.join(frontend, 'node_modules', '@playwright', 'test', 'cli.js');
  const result = spawnSync(
    process.execPath,
    [playwrightCli, 'test', '--config', 'e2e/auth.playwright.config.ts', ...process.argv.slice(2)],
    {
      cwd: frontend,
      stdio: 'inherit',
      env: {
        ...process.env,
        E2E_BASE_URL: `http://localhost:${WEB_PORT}`,
        E2E_MAIL_DIR: mailDir,
        E2E_ADMIN_EMAIL: adminEmail,
        E2E_ADMIN_PASSWORD: adminPassword,
      },
    }
  );
  exitCode = result.status ?? 1;
} catch (err) {
  console.error(String(err?.message || err));
  exitCode = 1;
} finally {
  stopAll();
  await new Promise((r) => setTimeout(r, 1000));
  try {
    fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
  } catch {
    console.warn(`Could not remove ${tmp}; delete it by hand.`);
  }
}
process.exit(exitCode);
