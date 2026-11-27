export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  organization_id?: string | null;
  role?: string | null;
}

const ACCESS_KEY = "churniq_access_token";
const REFRESH_KEY = "churniq_refresh_token";
const ORG_KEY = "churniq_org_id";
const ROLE_KEY = "churniq_role";

export function getStoredAuth(): AuthTokens | null {
  if (typeof window === "undefined") return null;
  const access_token = localStorage.getItem(ACCESS_KEY);
  const refresh_token = localStorage.getItem(REFRESH_KEY);
  if (!access_token || !refresh_token) return null;
  return {
    access_token,
    refresh_token,
    organization_id: localStorage.getItem(ORG_KEY),
    role: localStorage.getItem(ROLE_KEY),
  };
}

export function setStoredAuth(tokens: AuthTokens): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACCESS_KEY, tokens.access_token);
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
  if (tokens.organization_id) {
    localStorage.setItem(ORG_KEY, tokens.organization_id);
  }
  if (tokens.role) {
    localStorage.setItem(ROLE_KEY, tokens.role);
  }
}

export function clearStoredAuth(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(ORG_KEY);
  localStorage.removeItem(ROLE_KEY);
}
