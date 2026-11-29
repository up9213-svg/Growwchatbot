export type AnswerKind =
  | "fact"
  | "refusal"
  | "performance"
  | "pii"
  | "not_found"
  | "clarify";

export type Citation = {
  title: string;
  url: string;
};

export type ChatResponse = {
  kind: AnswerKind;
  answer: string;
  citation: Citation;
  last_updated: string;
  scheme: string | null;
  fact_type: string | null;
  request_id: string;
};

export type HealthInfo = {
  status: string;
  collection: string;
  chunk_count: number;
  last_ingested: string | null;
  model: string;
  embedding_model: string;
};

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; state: "loading" }
  | { id: string; role: "assistant"; state: "error"; text: string; retry: string }
  | { id: string; role: "assistant"; state: "success"; response: ChatResponse };
