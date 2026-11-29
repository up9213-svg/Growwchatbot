import { ExternalLink } from "lucide-react";

import type { Citation } from "../lib/types";

type Props = {
  citation: Citation;
};

export function CitationCard({ citation }: Props) {
  const safeUrl = /^https?:\/\//.test(citation.url) ? citation.url : "#";

  return (
    <a
      href={safeUrl}
      target="_blank"
      rel="noopener noreferrer"
      className="mt-3 inline-flex max-w-full items-center gap-2 rounded-xl border border-emerald-100 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-800 transition hover:border-emerald-300 hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40"
    >
      <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span className="min-w-0 truncate">{citation.title}</span>
    </a>
  );
}
