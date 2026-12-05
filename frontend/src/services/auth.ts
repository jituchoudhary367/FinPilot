import { apiRequest, setInMemoryCsrfToken } from "@/lib/api-client";
import type {
  AuthSessionResponse,
  ChangePasswordPayload,
  LoginPayload,
  MessageResponse,
  RegisterPayload,
  User,
} from "@/types/auth";

export async function registerAccount(payload: RegisterPayload): Promise<AuthSessionResponse> {
  const result = await apiRequest<AuthSessionResponse>("/auth/register", {
    method: "POST",
    body: payload,
    retryOnUnauthorized: false,
  });
  setInMemoryCsrfToken(result.csrf_token);
  return result;
}

export async function loginAccount(payload: LoginPayload): Promise<AuthSessionResponse> {
  const result = await apiRequest<AuthSessionResponse>("/auth/login", {
    method: "POST",
    body: payload,
    retryOnUnauthorized: false,
  });
  setInMemoryCsrfToken(result.csrf_token);
  return result;
}

export async function logoutAccount(): Promise<MessageResponse> {
  const result = await apiRequest<MessageResponse>("/auth/logout", {
    method: "POST",
    retryOnUnauthorized: false,
  });
  setInMemoryCsrfToken(null);
  return result;
}

export function fetchCurrentUser(): Promise<User> {
  return apiRequest<User>("/auth/me", {
    method: "GET",
    cache: "no-store",
  });
}

export async function changeAccountPassword(
  payload: ChangePasswordPayload
): Promise<MessageResponse> {
  const result = await apiRequest<MessageResponse>("/auth/change-password", {
    method: "POST",
    body: payload,
  });
  setInMemoryCsrfToken(null);
  return result;
}
