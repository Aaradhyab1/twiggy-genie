const TURBAN = "#d81b60";
const GOLD = "#ffc233";
const DARK_GOLD = "#d98a0b";

const head = (
  <>
    <path d="M63 70c-3 32 16 48 37 48s40-16 37-48Z" fill="#fff7e6" />
    <circle cx="74" cy="90" r="6" fill="#ffb3a1" />
    <circle cx="126" cy="90" r="6" fill="#ffb3a1" />
    <g fill="none" stroke="#3b1c12" strokeWidth="4" strokeLinecap="round">
      <path d="M80 82q5-7 10 0M110 82q5-7 10 0" />
      <path d="M90 95q10 11 20 0" />
    </g>
    <path d="M100 26c22-16 46 2 45 26 4 14-8 26-18 25-18-4-36-4-54 0-10 1-22-11-18-25-1-24 23-42 45-26Z" fill={TURBAN} />
    <path d="M62 74c10-22 30-34 54-44M57 56c12-14 24-22 38-27M88 70c14-14 32-22 54-24" fill="none" stroke="#a50f46" strokeWidth="3.5" strokeLinecap="round" />
    <path d="M100 34C92 18 98 6 114 0c4 16 0 28-14 34Z" fill="#8fd14f" />
    <path d="M101 32c2-10 6-18 11-26" fill="none" stroke="#3f8f3a" strokeWidth="2" strokeLinecap="round" />
    <circle cx="100" cy="40" r="8.5" fill={GOLD} stroke={DARK_GOLD} strokeWidth="2.5" />
  </>
);

/** Genie's face, for the header and next to replies. It's decoration. */
export function GenieFace() {
  return (
    <svg className="genie-face" viewBox="0 0 200 200" aria-hidden="true">
      <circle cx="100" cy="100" r="100" fill="#0f5a33" />
      <g transform="translate(-14 26) scale(1.14)">{head}</g>
    </svg>
  );
}

function Lamp() {
  return (
    <>
      <path d="M166 208c34-14 44 14 22 26-10 5-22 4-32 0" fill="none" stroke={DARK_GOLD} strokeWidth="9" strokeLinecap="round" />
      <path d="M12 196c24-2 32 10 52 10h96c10 0 12 8 8 16-10 22-34 32-62 32-42 0-60-18-72-36-6-9-14-16-22-22Z" fill={GOLD} />
      <path d="M48 226c16 18 36 24 64 23 22 0 40-8 50-20-12 18-32 25-56 25-28 0-46-10-58-28Z" fill={DARK_GOLD} />
      <path d="M84 254h44l12 14H72Z" fill={DARK_GOLD} />
      <path d="M70 206c4-12 18-18 36-18s32 6 36 18Z" fill={DARK_GOLD} />
      <path d="M62 218c20 6 62 6 90 0" fill="none" stroke="#fff0b8" strokeWidth="4" strokeLinecap="round" />
    </>
  );
}

/** Genie coming out of the lamp. */
export function Genie() {
  return (
    <svg className="genie" viewBox="0 0 220 270" aria-hidden="true">
      <g className="rising">
        <path d="M76 108c-22 4-22 36 10 46 20 7 34 12 22 26-6 7-8 10-2 16 10-4 34-14 34-32 0-14-6-18 6-28 12-10 10-26-10-28Z" fill="#ffe3ae" />
        <path d="M66 128c-20 2-34-6-42-20M144 126c18 4 34-2 44-18" fill="none" stroke="#fff7e6" strokeWidth="17" strokeLinecap="round" />
        <g transform="translate(8 6)">{head}</g>
      </g>
      <Lamp />
    </svg>
  );
}

export function EmptyThali() {
  return (
    <svg className="empty-thali" viewBox="0 50 160 62" aria-hidden="true">
      <ellipse cx="80" cy="96" rx="66" ry="12" fill="#000" opacity=".1" />
      <ellipse cx="80" cy="82" rx="68" ry="22" fill="#aebbb4" />
      <ellipse cx="80" cy="78" rx="68" ry="22" fill="#dfe7e2" />
      <ellipse cx="80" cy="78" rx="56" ry="16" fill="#c9d5ce" />
      {[
        [46, 72, "#ffb51f"],
        [80, 66, "#d8431d"],
        [114, 72, "#1d7d47"],
      ].map(([x, y, rim]) => (
        <g key={x}>
          <path d={`M${x} ${y}m-15 0c0 9 6 15 15 15s15-6 15-15Z`} fill="#8f9f97" />
          <ellipse cx={x} cy={y} rx="15" ry="5.5" fill="#ffffff" stroke={String(rim)} strokeWidth="3" />
        </g>
      ))}
    </svg>
  );
}
