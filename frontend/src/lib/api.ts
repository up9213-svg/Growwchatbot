import type { ChatResponse, HealthInfo } from "./types";

export class ApiError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiError";
  }
}

const GENERIC_ERROR =
  "I'm temporarily unable to answer. Please try again in a moment.";

/** Post one question. No key, history, or personal data is stored here. */
export async function postChat(
  message: string,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  let response: Response;
  try {
    response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
      signal,
    });
  } catch {
    throw new ApiError(GENERIC_ERROR);
  }

  if (response.status === 422) {
    throw new ApiError("Please ask a shorter question — under 1,000 characters.");
  }
  if (!response.ok) {
    throw new ApiError(GENERIC_ERROR);
  }

  let data: ChatResponse;
  try {
    data = (await response.json()) as ChatResponse;
  } catch {
    throw new ApiError(GENERIC_ERROR);
  }

  if (
    !data.kind ||
    !data.answer ||
    !data.citation?.url ||
    !/^https?:\/\//.test(data.citation.url)
  ) {
    throw new ApiError(GENERIC_ERROR);
  }
  return data;
}

/** Optional header hint: when the source pages were last ingested. */
export async function getHealth(): Promise<HealthInfo | null> {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) return null;
    return (await response.json()) as HealthInfo;
  } catch {
    return null;
  }
}
