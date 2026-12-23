export function Icon({
  name,
}: {
  name: "arrow" | "back" | "download" | "down";
}) {
  const paths = {
    arrow: "M3 12h17m-6-6 6 6-6 6",
    back: "M21 12H4m6-6-6 6 6 6",
    down: "m6 9 6 6 6-6",
    download: "M12 3v12m-5-5 5 5 5-5M4 19v2h16v-2",
  };
  return (
    <svg
      aria-hidden="true"
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.45"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}
export function Orbits() {
  return (
    <svg
      className="orbits"
      aria-hidden="true"
      viewBox="0 0 350 155"
      fill="none"
    >
      <g
        transform="translate(294 8) rotate(15)"
        stroke="currentColor"
        strokeWidth=".8"
      >
        {[25, 47, 73, 104, 140, 181, 230].map((r) => (
          <ellipse key={r} rx={r} ry={r * 0.57} />
        ))}
        {[
          [47, 0],
          [-80, 38],
          [-191, 73],
        ].map(([cx, cy]) => (
          <circle key={cx} cx={cx} cy={cy} r="3" fill="currentColor" />
        ))}
      </g>
    </svg>
  );
}
