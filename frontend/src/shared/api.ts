let operatorToken = "";
export function setOperatorToken(token: string) { operatorToken = token; }
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  if (operatorToken) headers.set("Authorization", "Bearer " + operatorToken);
  const response = await fetch("/api" + path, {...init, headers, cache:"no-store", credentials:"same-origin"});
  if (!response.ok) {
    if (response.status === 401 && !operatorToken) window.dispatchEvent(new Event("agentjam:session-expired"));
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "Request failed (" + response.status + ")");
  }
  return response.json() as Promise<T>;
}
export const errorMessage = (error: unknown) => error instanceof Error ? error.message : "Unexpected error";
