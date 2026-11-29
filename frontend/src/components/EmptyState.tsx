import { ArrowUpRight, ShieldCheck } from "lucide-react";

const EXAMPLES = [
  "What is the expense ratio of HDFC Flexi Cap Fund Direct Growth?",
  "What is the ELSS lock-in period for HDFC ELSS Tax Saver?",
  "What is the minimum SIP for HDFC Mid Cap Fund?",
] as const;

type Props = {
  onPick: (question: string) => void;
  disabled: boolean;
};

export function EmptyState({ onPick, disabled }: Props) {
  return (
    <div className="flex min-h-full flex-col items-center justify-center py-10 text-center">
      <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-[11px] font-medium text-emerald-700">
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
        Grounded in official public pages
      </div>

      <h1 className="max-w-xl text-3xl font-semibold tracking-tight text-groww-ink sm:text-4xl">
        Ask facts about HDFC Mutual Fund schemes.
      </h1>
      <p className="mt-3 max-w-lg text-sm leading-relaxed text-slate-500 sm:text-base">
        Expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, and more — answered
        from the five public Groww pages in scope.
      </p>

      <div className="mt-8 grid w-full max-w-xl gap-2.5">
        {EXAMPLES.map((question) => (
          <button
            key={question}
            type="button"
            disabled={disabled}
            onClick={() => onPick(question)}
            className="group flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-sm text-slate-700 shadow-soft transition hover:border-emerald-300 hover:bg-emerald-50/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span>{question}</span>
            <ArrowUpRight
              className="h-4 w-4 shrink-0 text-slate-400 transition group-hover:text-groww-green"
              aria-hidden="true"
            />
          </button>
        ))}
      </div>

      <p className="mt-6 text-xs font-medium text-slate-500">Facts-only. No investment advice.</p>
    </div>
  );
}
