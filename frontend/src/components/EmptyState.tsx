import { ArrowUpRight, BookOpenCheck, ShieldCheck, Sparkles } from "lucide-react";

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
    <div className="flex min-h-full flex-col items-center justify-center px-1 py-10 text-center sm:py-14">
      <div className="relative mb-5">
        <div className="absolute inset-0 scale-150 rounded-full bg-emerald-200/40 blur-2xl" />
        <div className="relative grid h-14 w-14 place-items-center rounded-2xl border border-emerald-100 bg-white shadow-card">
          <BookOpenCheck className="h-7 w-7 text-groww-green" aria-hidden="true" />
        </div>
      </div>

      <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50/80 px-3 py-1 text-[11px] font-semibold text-emerald-700">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
        Grounded in five frozen public pages
      </div>

      <h1 className="mt-5 max-w-2xl text-[1.85rem] font-semibold leading-tight tracking-tight text-groww-ink sm:text-4xl">
        Ask facts about <span className="text-groww-green">HDFC Mutual Fund</span> schemes.
      </h1>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-500 sm:text-base">
        Expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, and more — answered
        from the five public Groww pages in scope.
      </p>

      <div className="mt-8 w-full max-w-xl">
        <div className="mb-3 flex items-center justify-center gap-2 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400">
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          Try a question
        </div>
        <div className="grid gap-2.5">
          {EXAMPLES.map((question, index) => (
            <button
              key={question}
              type="button"
              disabled={disabled}
              onClick={() => onPick(question)}
              className="group flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-3.5 py-3 text-left shadow-[0_1px_2px_rgba(14,42,34,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-emerald-300 hover:bg-emerald-50/50 hover:shadow-card focus:outline-none focus-visible:ring-2 focus-visible:ring-groww-green/40 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0"
            >
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-slate-100 text-[11px] font-bold text-slate-500 transition group-hover:bg-emerald-100 group-hover:text-emerald-700">
                0{index + 1}
              </span>
              <span className="min-w-0 flex-1 text-sm font-medium text-slate-700">{question}</span>
              <ArrowUpRight
                className="h-4 w-4 shrink-0 text-slate-300 transition group-hover:text-groww-green"
                aria-hidden="true"
              />
            </button>
          ))}
        </div>
      </div>

      <div className="mt-7 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/70 px-3 py-1.5 text-xs font-medium text-slate-500">
        <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
        Facts-only. No investment advice.
      </div>
    </div>
  );
}
