export type OrbState = "idle" | "thinking" | "speaking";

interface OrbProps {
  /** Tailwind size classes, for example "size-9" or "size-72". */
  className?: string;
  state?: OrbState;
}

const MOTION: Record<OrbState, string> = {
  idle: "animate-orb-drift",
  thinking: "animate-orb-think",
  speaking: "animate-orb-speak",
};

/**
 * The glowing "AI orb": three soft colour blobs that drift.
 * It moves faster while an answer is written and pulses while it is read aloud.
 * Decoration only, so screen readers skip it.
 */
export function Orb({ className = "size-9", state = "idle" }: OrbProps) {
  const motion = MOTION[state];
  return (
    <span
      aria-hidden="true"
      className={`relative inline-block shrink-0 overflow-hidden rounded-full ${className}`}
      style={{ background: "var(--orb-b)" }}
    >
      <span
        className={`absolute -left-1/4 -top-1/4 size-full rounded-full blur-[6px] ${motion}`}
        style={{
          background:
            "radial-gradient(circle, var(--orb-a) 0%, transparent 70%)",
        }}
      />
      <span
        className={`absolute -bottom-1/4 -right-1/4 size-full rounded-full blur-[6px] ${motion}`}
        style={{
          background:
            "radial-gradient(circle, var(--orb-c) 0%, transparent 65%)",
          animationDelay: "-3s",
        }}
      />
      <span
        className="absolute inset-0 rounded-full"
        style={{
          background:
            "radial-gradient(circle at 35% 30%, rgb(255 255 255 / 0.55) 0%, transparent 45%)",
        }}
      />
    </span>
  );
}

/** The large, blurred version for the landing page and the empty chat page. */
export function OrbGlow({ className = "size-72", state = "idle" }: OrbProps) {
  const motion = MOTION[state];
  return (
    <span
      aria-hidden="true"
      className={`relative inline-block shrink-0 ${className}`}
    >
      <span
        className={`absolute inset-[8%] rounded-full opacity-80 blur-3xl ${motion}`}
        style={{
          background:
            "conic-gradient(from 200deg, var(--orb-a), var(--orb-b), var(--orb-c), var(--orb-a))",
        }}
      />
      <span
        className={`absolute inset-[26%] rounded-full blur-2xl ${motion}`}
        style={{
          background:
            "radial-gradient(circle at 40% 35%, var(--orb-c) 0%, var(--orb-a) 55%, transparent 75%)",
          animationDelay: "-4s",
        }}
      />
      <span
        className="absolute inset-[40%] rounded-full blur-xl"
        style={{ background: "rgb(255 255 255 / 0.7)" }}
      />
    </span>
  );
}
