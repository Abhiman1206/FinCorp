import { API_BASE_URL } from "../config/env";

export class ApiError extends Error {
  constructor(message, options) {
    super(message);
    this.name = "ApiError";
    this.status = options?.status;
    this.code = options?.code;
    this.requestId = options?.requestId;
    this.payload = options?.payload;
    this.fieldErrors = options?.fieldErrors || [];
  }
}

function withBaseUrl(path) {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${API_BASE_URL}${path}`;
}

export async function apiFetch(path, options = {}) {
  const {
    method = "GET",
    token,
    body,
    headers = {},
    expectText = false,
  } = options;

  const requestHeaders = {
    ...headers,
  };

  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }

  const hasBody = body !== undefined;
  if (hasBody) {
    requestHeaders["Content-Type"] = "application/json";
  }

  const response = await fetch(withBaseUrl(path), {
    method,
    headers: requestHeaders,
    body: hasBody ? JSON.stringify(body) : undefined,
  });

  if (expectText) {
    const text = await response.text();
    if (!response.ok) {
      throw new ApiError("Request failed", {
        status: response.status,
        payload: text,
      });
    }
    return text;
  }

  const responseContentType = response.headers.get("content-type") || "";
  const isJson = responseContentType.includes("application/json");
  const data = isJson ? await response.json() : { message: await response.text() };

  if (!response.ok) {
    throw new ApiError(data.message || "Request failed", {
      status: response.status,
      code: data.error_code,
      requestId: data.request_id,
      payload: data,
      fieldErrors: data.field_errors,
    });
  }

  return data;
}
