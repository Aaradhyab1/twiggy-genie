import type { ReactNode } from "react";

// Drawn for Twiggy, seen from above on a 100 × 100 grid.
const bowl = (sauce: string, extras: ReactNode) => (
  <>
    <circle cx="50" cy="50" r="33" fill="#b9c4c8" />
    <circle cx="50" cy="50" r="29" fill={sauce} />
    {extras}
  </>
);
const greens = (
  <g fill="#3f8f3a">
    <ellipse cx="42" cy="36" rx="5" ry="2.6" transform="rotate(-35 42 36)" />
    <ellipse cx="63" cy="58" rx="5" ry="2.6" transform="rotate(25 63 58)" />
    <ellipse cx="48" cy="66" rx="4" ry="2.2" transform="rotate(70 48 66)" />
  </g>
);
const dots = (points: [number, number][], r: number, fill: string) =>
  points.map(([x, y]) => <circle key={`${x}-${y}`} cx={x} cy={y} r={r} fill={fill} />);

const FOOD = {
  dosa: (
    <>
      <g transform="rotate(-24 50 44)">
        <rect x="12" y="30" width="76" height="25" rx="12" fill="#dd9430" />
        <path d="M20 37h58M17 43h64M22 49h56" stroke="#b56a1c" strokeWidth="2.2" strokeLinecap="round" />
      </g>
      <circle cx="38" cy="74" r="11" fill="#fdf8e8" />
      <circle cx="66" cy="69" r="13" fill="#d4581c" />
      {dots([[36, 72], [41, 76], [63, 66], [70, 72]], 1.8, "#3f8f3a")}
    </>
  ),
  idli: (
    <>
      {[[37, 38], [62, 36], [50, 58]].map(([x, y]) => (
        <g key={x}>
          <ellipse cx={x} cy={y + 2} rx="17" ry="14" fill="#ddd3b4" />
          <ellipse cx={x} cy={y} rx="17" ry="14" fill="#fdf8e8" />
        </g>
      ))}
      <circle cx="74" cy="68" r="12" fill="#d4581c" />
      {dots([[71, 66], [77, 70]], 1.8, "#3f8f3a")}
    </>
  ),
  vada: (
    <>
      <g fill="none" stroke="#b86a24" strokeWidth="13">
        <circle cx="37" cy="40" r="11" />
        <circle cx="65" cy="42" r="11" />
        <circle cx="50" cy="66" r="11" />
      </g>
      {dots([[29, 34], [45, 45], [73, 36], [58, 50], [41, 70], [59, 63]], 1.6, "#7a3f10")}
    </>
  ),
  curry: bowl(
    "#d9531e",
    <>
      <path d="M33 52c4-14 26-18 31-6s-12 20-19 12 6-13 11-8" fill="none" stroke="#ffe9c4" strokeWidth="3" strokeLinecap="round" />
      <g fill="#fff3d6">
        <rect x="34" y="34" width="11" height="11" rx="2" transform="rotate(20 39 39)" />
        <rect x="58" y="60" width="11" height="11" rx="2" transform="rotate(-15 63 65)" />
        <rect x="35" y="61" width="10" height="10" rx="2" transform="rotate(40 40 66)" />
      </g>
      {greens}
    </>,
  ),
  meat: bowl(
    "#a83a17",
    <>
      <g fill="#7b2a10">
        <ellipse cx="41" cy="42" rx="10" ry="7" transform="rotate(-20 41 42)" />
        <ellipse cx="61" cy="47" rx="10" ry="7" transform="rotate(30 61 47)" />
        <ellipse cx="46" cy="62" rx="10" ry="7" transform="rotate(10 46 62)" />
      </g>
      {greens}
    </>,
  ),
  dal: bowl(
    "#7d3d1c",
    <>
      <path d="M36 50c6-12 24-12 28 0s-14 14-16 5" fill="none" stroke="#fbe7c6" strokeWidth="3.2" strokeLinecap="round" />
      <circle cx="60" cy="38" r="4" fill="#ffd45e" />
      {greens}
    </>,
  ),
  rice: (
    <>
      <circle cx="50" cy="50" r="32" fill="#f6c43f" />
      <g stroke="#fff6d8" strokeWidth="3" strokeLinecap="round">
        <path d="M34 36l6 3M48 28l6 4M63 36l5-4M30 50l7-2M44 45l5 5M58 47l7 1M36 62l5-4M49 60l6 3M64 62l5-4M45 72l6-2" />
      </g>
      <g stroke="#d9531e" strokeWidth="3" strokeLinecap="round">
        <path d="M41 32l4 4M56 38l5 3M70 48l3 4M38 55l5 2M56 55l3 5M58 71l4-4" />
      </g>
      <circle cx="66" cy="67" r="8" fill="none" stroke="#c2366f" strokeWidth="2.6" />
      <circle cx="66" cy="67" r="4" fill="none" stroke="#c2366f" strokeWidth="1.8" />
      {greens}
    </>
  ),
  noodles: (
    <>
      <circle cx="50" cy="50" r="31" fill="#e8ad3f" />
      <g fill="none" stroke="#fbdc8b" strokeWidth="3.4" strokeLinecap="round">
        <path d="M27 42c8-10 14 8 23 0s15 6 22-1M24 53c9-9 16 8 26 0s17 7 26-1M31 65c7-8 13 6 20 0s12 5 18-1" />
      </g>
      <g strokeWidth="4" strokeLinecap="round">
        <path d="M38 34l7 5M62 60l6-5" stroke="#cf2f27" />
        <path d="M60 33l-6 5M38 58l-6 4M50 70l7 1" stroke="#3f8f3a" />
      </g>
      <path d="M66 12l22 60M76 10l16 60" stroke="#8a4a20" strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  puri: (
    <>
      {[[34, 32], [60, 28], [28, 57], [54, 53], [76, 50], [46, 77], [70, 74]].map(([x, y]) => (
        <g key={x}>
          <circle cx={x} cy={y} r="12.5" fill="#dd9c42" />
          <circle cx={x} cy={y} r="6.5" fill="#6f8f2c" />
          <circle cx={x + 1.5} cy={y - 1} r="2.4" fill="#fff1c9" />
        </g>
      ))}
    </>
  ),
  bread: (
    <>
      <circle cx="46" cy="48" r="31" fill="#e6b469" />
      {dots([[33, 36], [52, 30], [62, 45], [31, 56], [50, 64], [44, 47]], 3.6, "#b4742c")}
      <rect x="45" y="41" width="12" height="11" rx="2" fill="#fff0a6" transform="rotate(15 51 46)" />
      <circle cx="75" cy="73" r="13" fill="#d4581c" />
      {dots([[72, 71], [78, 75]], 1.8, "#3f8f3a")}
    </>
  ),
  roll: (
    <>
      {[0, 30].map((down) => (
        <g key={down} transform={`translate(0 ${down}) rotate(-18 50 36)`}>
          <rect x="16" y="24" width="68" height="23" rx="11" fill="#e3a953" />
          <path d="M16 35.5a11 11 0 0 1 11-11h21v23H27a11 11 0 0 1-11-11" fill="#fdf8e8" />
          <ellipse cx="80" cy="35.5" rx="6" ry="9" fill="#7fae3c" />
          {dots([[79, 32], [81, 39]], 2.4, "#cf2f27")}
        </g>
      ))}
    </>
  ),
  fish: (
    <>
      <path d="M14 50c12-23 40-26 57-6l15-13c3 12 3 26 0 38L71 56c-17 20-45 17-57-6Z" fill="#cf6a2b" />
      <path d="M38 36c5 9 5 19 0 28M50 34c5 10 5 22 0 32M61 38c4 8 4 16 0 24" fill="none" stroke="#8e3c12" strokeWidth="3" strokeLinecap="round" />
      <circle cx="26" cy="46" r="3" fill="#3a1a0a" />
      <circle cx="70" cy="77" r="11" fill="#f7dc4a" />
      <path d="M70 68v18M61 77h18M64 71l12 12M76 71 64 83" stroke="#fff8cf" strokeWidth="1.8" />
    </>
  ),
  salad: bowl(
    "#5fa043",
    <>
      <g fill="#8cc75a">
        <ellipse cx="38" cy="42" rx="13" ry="7" transform="rotate(-40 38 42)" />
        <ellipse cx="62" cy="40" rx="13" ry="7" transform="rotate(35 62 40)" />
        <ellipse cx="50" cy="66" rx="13" ry="7" />
      </g>
      {dots([[42, 57], [64, 57]], 7, "#d9342b")}
      {dots([[52, 47], [55, 65]], 6, "#dff0c0")}
      {dots([[52, 47], [55, 65]], 2.4, "#a9cf7f")}
    </>,
  ),
  jamun: bowl(
    "#e79a34",
    <>
      {dots([[39, 42], [61, 42], [50, 61]], 11.5, "#7b2e10")}
      {dots([[36, 38], [58, 38], [47, 57]], 3, "#c0703f")}
      <path d="M41 45l4 1M63 46l3-3M51 65l4-2" stroke="#9ccb4d" strokeWidth="3" strokeLinecap="round" />
    </>,
  ),
  custard: bowl(
    "#fff0b8",
    <>
      {dots([[40, 40], [60, 58], [46, 65]], 5.5, "#d9342b")}
      {dots([[58, 38], [38, 55]], 5.5, "#8cc75a")}
      {dots([[50, 50], [66, 48]], 4.5, "#f39a2b")}
    </>,
  ),
  slab: (
    <>
      {[[28, 26], [52, 34], [36, 55]].map(([x, y]) => (
        <g key={x} transform={`rotate(-10 ${x} ${y})`}>
          <rect x={x} y={y} width="25" height="21" rx="3" fill="#5a2a14" />
          {dots([[x + 7, y + 7], [x + 17, y + 12], [x + 9, y + 15]], 2.4, "#d9a45a")}
        </g>
      ))}
    </>
  ),
  thali: (
    <>
      <circle cx="50" cy="52" r="16" fill="#fdf8e8" />
      {dots([[26, 34], [50, 22], [74, 34]], 12, "#9fabb0")}
      {dots([[26, 34]], 9, "#d9531e")}
      {dots([[50, 22]], 9, "#f2b632")}
      {dots([[74, 34]], 9, "#5fa043")}
      <path d="M22 64c8-10 18-8 22 2s-8 20-16 16-10-12-6-18Z" fill="#e6b469" />
      <circle cx="74" cy="68" r="9" fill="#7b2e10" />
    </>
  ),
};

// The first match wins, so the more exact words come first.
const BY_NAME: [RegExp, keyof typeof FOOD][] = [
  [/dosa/, "dosa"],
  [/idli|upma|khichdi/, "idli"],
  [/medu vada/, "vada"],
  [/biryani|rice/, "rice"],
  [/noodles/, "noodles"],
  [/puri|chaat/, "puri"],
  [/roll|vada pav|dabeli/, "roll"],
  [/paratha|bhature|pav/, "bread"],
  [/salad|bowl/, "salad"],
  [/jamun/, "jamun"],
  [/custard|rasmalai/, "custard"],
  [/brownie|chikki/, "slab"],
  [/thali/, "thali"],
  [/fish|prawn|crab/, "fish"],
  [/chicken|mutton|rogan/, "meat"],
  [/dal/, "dal"],
];

/** A drawing of a dish. It's decoration, so screen readers skip it. */
export function Plate({ dish }: { dish: string }) {
  const name = dish.toLowerCase();
  const kind = BY_NAME.find(([pattern]) => pattern.test(name))?.[1] ?? "curry";
  return (
    <svg className="plate" viewBox="0 0 100 100" aria-hidden="true">
      <circle cx="50" cy="52" r="48" fill="#000" opacity=".12" />
      <circle cx="50" cy="50" r="48" fill="#e3e8ea" />
      <circle cx="50" cy="50" r="42" fill="#f6f8f8" />
      {FOOD[kind]}
    </svg>
  );
}

/** A cut banana leaf to serve things on. */
export function Leaf({ children }: { children: ReactNode }) {
  const veins = Array.from({ length: 15 }, (_, index) => 90 + index * 50);
  return (
    <div className="leaf">
      <svg viewBox="0 0 800 300" preserveAspectRatio="none" aria-hidden="true">
        <path d="M800 0v300H170C70 300 0 240 0 150S70 0 170 0Z" fill="#1c7a45" />
        <g fill="none" stroke="#2f9458" strokeWidth="2">
          {veins.map((x) => (
            <path key={x} d={`M${x} 150q30-90 85-146M${x} 150q30 90 85 146`} />
          ))}
        </g>
        <path d="M0 150h800" stroke="#a6d86f" strokeWidth="5" />
      </svg>
      <div className="servings">{children}</div>
    </div>
  );
}
