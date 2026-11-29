import { useId } from "react";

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
 * This small round form is for the logo and next to an answer.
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

const WAVE_SPEED: Record<OrbState, number> = {
  idle: 1,
  thinking: 0.3,
  speaking: 0.14,
};

// Each ribbon is a thin lens shape: pointed at both ends, curved in the middle.
const RIBBONS = [
  {
    d: "M10 100 C90 5 190 195 310 100 C200 152 110 58 10 100 Z",
    color: "var(--orb-a)",
    motion: "animate-wave-a",
    seconds: 7,
    blur: 7,
    opacity: 0.9,
  },
  {
    d: "M18 100 C110 190 200 10 302 100 C210 58 120 148 18 100 Z",
    color: "var(--orb-b)",
    motion: "animate-wave-b",
    seconds: 9,
    blur: 8,
    opacity: 0.85,
  },
  {
    d: "M50 100 C130 25 215 145 300 100 C225 124 140 66 50 100 Z",
    color: "var(--orb-c)",
    motion: "animate-wave-a",
    seconds: 11,
    blur: 9,
    opacity: 0.8,
  },
  {
    d: "M24 100 C110 50 190 145 296 100 C200 124 115 78 24 100 Z",
    color: "var(--orb-d)",
    motion: "animate-wave-b",
    seconds: 6,
    blur: 3,
    opacity: 0.95,
  },
] as const;

/**
 * The large "AI wave" of the landing page and the empty chat page: a few glowing
 * ribbons that slowly twist. Give it a width; the height follows (8:5).
 */
export function OrbWave({ className = "w-72", state = "idle" }: OrbProps) {
  const id = useId();
  const speed = WAVE_SPEED[state];
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 320 200"
      className={`shrink-0 overflow-visible ${className}`}
    >
      <defs>
        <radialGradient id={`${id}-halo`} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="var(--orb-a)" stopOpacity="0.45" />
          <stop offset="55%" stopColor="var(--orb-b)" stopOpacity="0.2" />
          <stop offset="100%" stopColor="var(--orb-b)" stopOpacity="0" />
        </radialGradient>
        <filter id={`${id}-soft`} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="16" />
        </filter>
        {RIBBONS.map((ribbon, position) => (
          <filter
            key={position}
            id={`${id}-blur-${position}`}
            x="-20%"
            y="-200%"
            width="140%"
            height="500%"
          >
            <feGaussianBlur stdDeviation={ribbon.blur} />
          </filter>
        ))}
      </defs>
      {/* The soft diamond of light behind the ribbons. */}
      <path
        d="M160 -10 L330 100 L160 210 L-10 100 Z"
        fill={`url(#${id}-halo)`}
        filter={`url(#${id}-soft)`}
        className="animate-orb-drift"
        style={{ transformBox: "fill-box", transformOrigin: "center" }}
      />
      {RIBBONS.map((ribbon, position) => (
        <path
          key={position}
          d={ribbon.d}
          fill={ribbon.color}
          opacity={ribbon.opacity}
          filter={`url(#${id}-blur-${position})`}
          className={ribbon.motion}
          style={{
            transformBox: "fill-box",
            transformOrigin: "center",
            animationDuration: `${ribbon.seconds * speed}s`,
          }}
        />
      ))}
    </svg>
  );
}

const RING_MOTION: Record<OrbState, string> = {
  idle: "animate-ring-idle group-hover:[animation-duration:2.5s]",
  thinking: "animate-ring-think",
  speaking: "animate-ring-speak",
};

/**
 * The orb next to an answer, inside a bright "rep" ring: like one repetition of a
 * workout. The ring turns slowly, spins while the answer is written, pulses while it
 * is read aloud, and speeds up under the mouse. Decoration only.
 */
export function RepOrb({ className = "size-9", state = "idle" }: OrbProps) {
  const id = useId();
  return (
    <span
      aria-hidden="true"
      className={`group relative inline-flex shrink-0 items-center justify-center rounded-full transition-transform duration-200 hover:scale-110 ${className}`}
      style={{
        filter:
          "drop-shadow(0 0 6px color-mix(in srgb, var(--orb-a) 55%, transparent))",
      }}
    >
      <svg
        viewBox="0 0 40 40"
        className={`absolute inset-0 size-full ${RING_MOTION[state]}`}
      >
        <defs>
          <linearGradient id={`${id}-ring`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="var(--orb-a)" />
            <stop offset="55%" stopColor="var(--orb-c)" />
            <stop offset="100%" stopColor="var(--orb-d)" />
          </linearGradient>
        </defs>
        <circle
          cx="20"
          cy="20"
          r="17"
          fill="none"
          stroke="var(--orb-d)"
          strokeOpacity="0.45"
          strokeWidth="3"
        />
        <circle
          cx="20"
          cy="20"
          r="17"
          fill="none"
          stroke={`url(#${id}-ring)`}
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray="72 107"
          transform="rotate(-90 20 20)"
        />
      </svg>
      <Orb className="size-[66%] saturate-150" state={state} />
    </span>
  );
}
