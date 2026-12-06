import { motion, useReducedMotion } from "framer-motion";

function wavePath(width: number, height: number, seed: number, spikes: boolean) {
  const pts: string[] = [];
  const mid = height / 2;
  for (let x = 0; x <= width; x += 6) {
    const t = x / width;
    let y = Math.sin(t * 22 + seed) * 6 + Math.sin(t * 61 + seed * 2) * 3;
    if (spikes && t > 0.62) y += Math.sin(t * 140) * 18 * (t - 0.62) * 2.6;
    pts.push(`${x},${(mid + y).toFixed(1)}`);
  }
  return `M${pts.join(" L")}`;
}

export function Waveform({ className, seed = 1, spikes = true, delay = 0.4 }: { className?: string; seed?: number; spikes?: boolean; delay?: number }) {
  const reduced = useReducedMotion();
  const d = wavePath(1200, 120, seed, spikes);
  return (
    <svg viewBox="0 0 1200 120" preserveAspectRatio="none" className={className} aria-hidden>
      <motion.path
        d={d}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.25}
        vectorEffect="non-scaling-stroke"
        pathLength={1}
        strokeDasharray="1 1"
        initial={{ strokeDashoffset: reduced ? 0 : 1, opacity: 0 }}
        animate={{ strokeDashoffset: 0, opacity: 1 }}
        transition={{ duration: reduced ? 0 : 2.4, delay, ease: [0.22, 1, 0.36, 1] }}
      />
      {!reduced && (
        <motion.rect
          y={0} width={2} height={120} fill="currentColor" opacity={0.5}
          initial={{ x: 0 }} animate={{ x: [0, 1200] }}
          transition={{ duration: 9, repeat: Infinity, ease: "linear", delay: delay + 2.4 }}
        />
      )}
    </svg>
  );
}
