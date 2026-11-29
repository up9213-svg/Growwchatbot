/** Render ingestion dates as `DD Mon YYYY` without timezone drift. */
export function formatSourceDate(value: string | null | undefined): string {
  if (!value) return "unknown date";

  const iso = value.length === 10 ? `${value}T00:00:00Z` : value;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}
