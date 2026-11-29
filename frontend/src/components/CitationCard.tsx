import { ArrowUpRight, ExternalLink } from "lucide-react";

import type { Citation } from "../lib/types";

type Props = {
  citation: Citation;
};

function sourceHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "source";
  }
}

export function CitationCard({ citation }: Props) {
  const safeUrl = /^https?:\/\//.test(citation.url) ? citation.url : "#";

  return (
    <a
      href={safeUrl}
      target="_blank"
      rel="noopener noreferrer"
      className="group mt-3 flex w-full items-center gap-3 rounded-xl border border-emerald-100 bg-emerald-50/60 px-3 py-2.5 transition hover:border-emerald-300 hover:bg-emerald-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40"
    >
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white text-emerald-600 ring-1 ring-emerald-100">
        <ExternalLink className="h-4 w-4" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700">
          Source
          <span className="rounded bg-white/80 px-1 py-px font-medium normal-case tracking-normal text-emerald-700/70">
            {sourceHost(safeUrl)}
          </span>
        </span>
        <span className="mt-0.5 block truncate text-xs font-medium text-emerald-900">
          {citation.title}
        </span>
      </span>
      <ArrowUpRight
        className="h-4 w-4 shrink-0 text-emerald-500 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
        aria-hidden="true"
      />
    </a>
  );
}
