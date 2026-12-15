import { apiRequest } from "./client";

export type UserRole = "student" | "teacher" | "admin";

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type LoginPayload = {
  email: string;
  password: string;
};

export type RegisterPayload = {
  email: string;
  password: string;
  full_name: string;
};

export async function fetchCsrf(): Promise<void> {
  await apiRequest<{ csrf_token: string }>("/api/auth/csrf");
}

export async function login(payload: LoginPayload): Promise<User> {
  return apiRequest<User>("/api/auth/login", {
    method: "POST",
    body: payload,
  });
}

export async function register(payload: RegisterPayload): Promise<User> {
  return apiRequest<User>("/api/auth/register", {
    method: "POST",
    body: payload,
  });
}

export async function logout(): Promise<void> {
  await apiRequest<void>("/api/auth/logout", {
    method: "POST",
    csrf: true,
  });
}

export async function getCurrentUser(): Promise<User> {
  return apiRequest<User>("/api/auth/me");
}
