export type UserRole = 'USER' | 'ADMIN';

export interface User {
  id: string;
  email: string;
  displayName: string | null;
  role: UserRole;
  emailVerified: boolean;
  createdAt: string | null;
}

export interface AuthSession {
  user: User;
  accessToken: string;
  expiresAt: string;
}

export type CodePurpose = 'SIGNUP_VERIFY' | 'PASSWORD_RESET';
