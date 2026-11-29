export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  scaffold?: boolean;
};

type Props = {
  message: ChatMessage;
};

export function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={[
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
          isUser
            ? "rounded-br-md bg-groww-green text-white"
            : "rounded-bl-md border border-slate-200 bg-white text-slate-700 shadow-soft",
        ].join(" ")}
      >
        {message.scaffold ? (
          <span className="mb-1 inline-block rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700 ring-1 ring-amber-600/15">
            Scaffold
          </span>
        ) : null}
        <p className="whitespace-pre-wrap">{message.text}</p>
      </div>
    </div>
  );
}
