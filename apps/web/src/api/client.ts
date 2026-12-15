export type ValidationIssue = {
  loc?: Array<string | number>;
  msg?: string;
  type?: string;
};

export type ApiErrorBody = {
  title?: string;
  detail?: string;
  code?: string;
  status?: number;
  errors?: ValidationIssue[];
};

export class ApiError extends Error {
  status: number;
  code?: string;
  issues: ValidationIssue[];

  constructor(status: number, message: string, code?: string, issues: ValidationIssue[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.issues = issues;
  }
}

function getCsrfToken(): string | null {
  const match = document.cookie.match(/(?:^|;\s*)nz_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

type RequestOptions = {
  method?: string;
  body?: unknown;
  csrf?: boolean;
};

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  const init: RequestInit = {
    method: options.method ?? "GET",
    credentials: "include",
    headers,
  };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }

  if (options.csrf) {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
  }

  const response = await fetch(path, init);

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? ((await response.json()) as unknown) : await response.text();

  if (!response.ok) {
    const body = (isJson ? (payload as ApiErrorBody) : null) ?? null;
    const message = body?.detail || body?.title || `Request failed with status ${response.status}`;
    throw new ApiError(response.status, message, body?.code, body?.errors);
  }

  return payload as T;
}
