/**
 * Fluent-style icon set for the desktop shell.
 *
 * Drawn as inline SVG on a 20×20 grid with a 1.5px stroke, matching the
 * weight of the WinUI Segoe Fluent Icons set at 16px. Inline paths instead of
 * an icon font: the app ships no extra dependency, the icons inherit
 * `currentColor` (so hover, pressed, disabled and high-contrast states come
 * for free), and they render the same on any platform.
 */

import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

const ICON_BASE = {
  viewBox: "0 0 20 20",
  width: 16,
  height: 16,
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.5,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
  focusable: false,
} as const;

/** Call Backend — a call going out to the backend process. */
export function SendIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M3.25 10h8.5" />
      <path d="M8.9 6.4 12.5 10l-3.6 3.6" />
      <path d="M16.25 4.5v11" />
    </svg>
  );
}

/** Increment Counter — plus. */
export function AddIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M10 4.5v11" />
      <path d="M4.5 10h11" />
    </svg>
  );
}

/** Fibonacci — calculator. */
export function CalculatorIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <rect x="4.25" y="2.75" width="11.5" height="14.5" rx="2" />
      <path d="M4.25 7.25h11.5" />
      <path d="M7.4 10.4h.01M10 10.4h.01M12.6 10.4h.01M7.4 13.4h.01M10 13.4h.01M12.6 13.4h.01" />
    </svg>
  );
}

/** Analyze Text — document with text lines. */
export function TextIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M11.5 2.75H6.25a1 1 0 0 0-1 1v12.5a1 1 0 0 0 1 1h7.5a1 1 0 0 0 1-1V6z" />
      <path d="M11.25 2.85v3.4h3.4" />
      <path d="M7.5 10.25h5" />
      <path d="M7.5 13.25h5" />
    </svg>
  );
}

/** Statistics — bar chart. */
export function ChartIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M3.25 16.25h13.5" />
      <path d="M6.4 13.5V9.25" />
      <path d="M10 13.5V5.75" />
      <path d="M13.6 13.5v-2.75" />
    </svg>
  );
}

/** System Info — info. */
export function InfoIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <circle cx="10" cy="10" r="6.75" />
      <path d="M10 9.1v4.15" />
      <path d="M10 6.5h.01" />
    </svg>
  );
}

/** Notification — bell. */
export function BellIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M6.35 8.6a3.65 3.65 0 0 1 7.3 0c0 2.35.6 3.45 1.3 4.35H5.05c.7-.9 1.3-2 1.3-4.35z" />
      <path d="M8.4 15.5a1.7 1.7 0 0 0 3.2 0" />
    </svg>
  );
}

/** Close App — power. */
export function PowerIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M10 3.25v5.9" />
      <path d="M13.95 5.15a6.3 6.3 0 1 1-7.9 0" />
    </svg>
  );
}

/** Server time — clock. */
export function ClockIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <circle cx="10" cy="10" r="6.5" />
      <path d="M10 6.35v3.85l2.55 1.5" />
    </svg>
  );
}

/** Error state — warning triangle. */
export function WarningIcon(props: IconProps) {
  return (
    <svg {...ICON_BASE} {...props}>
      <path d="M10 3.4 17 16H3z" />
      <path d="M10 8.1v3.3" />
      <path d="M10 13.9h.01" />
    </svg>
  );
}

/** App identity mark: accent tile with an equalizer glyph. */
export function AppMarkIcon(props: IconProps) {
  return (
    <svg
      viewBox="0 0 20 20"
      width={20}
      height={20}
      aria-hidden
      focusable={false}
      {...props}
    >
      <defs>
        <linearGradient id="app-mark-fill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#0a5cad" />
          <stop offset="0.55" stopColor="#0a72cc" />
          <stop offset="1" stopColor="#4cc2ff" />
        </linearGradient>
      </defs>
      <rect width="20" height="20" rx="4.5" fill="url(#app-mark-fill)" />
      <path
        d="M6.4 12.6V9.9M10 12.6V7.4M13.6 12.6v-4.1"
        stroke="#fff"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}
