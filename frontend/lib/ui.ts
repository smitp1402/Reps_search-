// Class names shared by several pages, so buttons and fields look the same everywhere.

const FOCUS =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";
const DISABLED = "disabled:cursor-not-allowed disabled:opacity-40";
const BUTTON_BASE = `inline-flex items-center justify-center gap-2 rounded-lg font-medium transition duration-150 ${FOCUS} ${DISABLED}`;

/** The dark main button. */
export const INK_BUTTON = `${BUTTON_BASE} bg-ink text-ink-foreground hover:opacity-90 active:opacity-80`;

/** The indigo button for the single most important action of a card. */
export const PRIMARY_BUTTON = `${BUTTON_BASE} bg-primary text-primary-foreground hover:opacity-90 active:opacity-80`;

/** The quiet button with a border. */
export const OUTLINE_BUTTON = `${BUTTON_BASE} border border-border bg-surface hover:border-primary hover:text-primary active:opacity-80`;

/** The small tinted button, for example "Listen" or "Open file". */
export const SOFT_BUTTON = `${BUTTON_BASE} bg-primary-soft text-primary hover:opacity-80 active:opacity-70`;

/** A link that looks like text. */
export const TEXT_LINK = `rounded-sm text-primary underline underline-offset-2 hover:no-underline ${FOCUS}`;

export const FIELD =
  "w-full rounded-lg border border-border bg-surface-soft px-3.5 py-2.5 text-base text-foreground " +
  "transition-colors duration-150 placeholder:text-muted hover:border-muted " +
  `aria-[invalid=true]:border-danger ${FOCUS} ${DISABLED}`;

export const CARD = "rounded-2xl border border-border bg-surface shadow-card";

export const FOCUS_RING = FOCUS;
