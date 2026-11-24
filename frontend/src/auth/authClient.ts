import { User, AuthSession, LoginCredentials, RegisterData } from './types';

const SESSION_STORAGE_KEY = 'regintel_auth_session';
const USERS_STORAGE_KEY = 'regintel_auth_users';

export interface IAuthClient {
  login(credentials: LoginCredentials, adminOnly?: boolean): Promise<AuthSession>;
  register(data: RegisterData): Promise<AuthSession>;
  logout(): Promise<void>;
  me(): Promise<User | null>;
  switchUser(role: 'USER' | 'ADMIN'): Promise<AuthSession>;
}

// Default seeded mock users
const SEEDED_USERS: User[] = [
  {
    id: 'user-customer-001',
    email: 'user@regintel.com',
    name: 'Jane Investor',
    role: 'USER',
    createdAt: new Date().toISOString(),
  },
  {
    id: 'user-admin-001',
    email: 'admin@regintel.com',
    name: 'Lead Operator',
    role: 'ADMIN',
    createdAt: new Date().toISOString(),
  },
];

export class MockAuthClient implements IAuthClient {
  private getStoredUsers(): User[] {
    try {
      const data = localStorage.getItem(USERS_STORAGE_KEY);
      if (data) {
        return JSON.parse(data);
      }
    } catch {
      // Ignore storage errors in restricted contexts
    }
    // Initialize default users if none present
    this.saveUsers(SEEDED_USERS);
    return SEEDED_USERS;
  }

  private saveUsers(users: User[]): void {
    try {
      localStorage.setItem(USERS_STORAGE_KEY, JSON.stringify(users));
    } catch {
      // Ignore storage errors
    }
  }

  private getStoredSession(): AuthSession | null {
    try {
      const data = localStorage.getItem(SESSION_STORAGE_KEY);
      if (data) {
        return JSON.parse(data);
      }
    } catch {
      // Ignore
    }
    return null;
  }

  private saveSession(session: AuthSession | null): void {
    try {
      if (session) {
        localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
      } else {
        localStorage.removeItem(SESSION_STORAGE_KEY);
      }
    } catch {
      // Ignore
    }
  }

  async login(credentials: LoginCredentials, adminOnly = false): Promise<AuthSession> {
    // Note: In the future production backend, admin login attempts will be strictly
    // rate-limited (e.g. 5 attempts / 15 min), logged with IP/device fingerprinting,
    // and evaluated via security audit trails.
    await new Promise((r) => setTimeout(r, 150));

    const users = this.getStoredUsers();
    const cleanEmail = credentials.email.trim().toLowerCase();
    const user = users.find((u) => u.email.toLowerCase() === cleanEmail);

    // Generic error string to prevent account enumeration / role leakage
    const invalidCredentialsError = new Error('Invalid email or password');

    if (!user) {
      throw invalidCredentialsError;
    }

    // Passwords accepted in mock mode: 'password123' for customer, 'admin123' for admin, or any >= 6 chars for registered users
    const isValidPassword =
      credentials.password.length >= 6 ||
      credentials.password === 'password123' ||
      credentials.password === 'admin123';

    if (!isValidPassword) {
      throw invalidCredentialsError;
    }

    // If /admin/login endpoint is used, reject non-admins with identical generic error
    // so attackers cannot determine whether the email exists as a customer
    if (adminOnly && user.role !== 'ADMIN') {
      throw invalidCredentialsError;
    }

    const session: AuthSession = {
      user,
      token: `mock-jwt-token-${user.role.toLowerCase()}-${Date.now()}`,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
    };

    this.saveSession(session);
    return session;
  }

  async register(data: RegisterData): Promise<AuthSession> {
    await new Promise((r) => setTimeout(r, 150));

    if (!data.name.trim() || !data.email.trim() || !data.password) {
      throw new Error('All fields are required');
    }
    if (data.password.length < 6) {
      throw new Error('Password must be at least 6 characters long');
    }

    const users = this.getStoredUsers();
    const cleanEmail = data.email.trim().toLowerCase();

    if (users.some((u) => u.email.toLowerCase() === cleanEmail)) {
      throw new Error('An account with this email already exists');
    }

    // Requirement: Self sign-up ALWAYS creates a CUSTOMER (role: 'USER').
    // There is no mechanism to create an administrator through registration.
    const newUser: User = {
      id: `user-customer-${Date.now()}`,
      email: cleanEmail,
      name: data.name.trim(),
      role: 'USER',
      createdAt: new Date().toISOString(),
    };

    const updatedUsers = [...users, newUser];
    this.saveUsers(updatedUsers);

    const session: AuthSession = {
      user: newUser,
      token: `mock-jwt-token-user-${Date.now()}`,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
    };

    this.saveSession(session);
    return session;
  }

  async logout(): Promise<void> {
    this.saveSession(null);
  }

  async me(): Promise<User | null> {
    const session = this.getStoredSession();
    if (!session) return null;

    // Verify user still exists in database
    const users = this.getStoredUsers();
    const currentUser = users.find((u) => u.id === session.user.id);
    return currentUser || null;
  }

  async switchUser(targetRole: 'USER' | 'ADMIN'): Promise<AuthSession> {
    const users = this.getStoredUsers();
    const targetUser = users.find((u) => u.role === targetRole) || SEEDED_USERS.find((u) => u.role === targetRole)!;
    const session: AuthSession = {
      user: targetUser,
      token: `mock-jwt-token-${targetRole.toLowerCase()}-${Date.now()}`,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
    };
    this.saveSession(session);
    return session;
  }
}

export const authClient: IAuthClient = new MockAuthClient();

