import { useEffect, useRef } from "react";
import { animate, useInView, useReducedMotion } from "framer-motion";

export function AnimatedNumber({ value, digits = 0, className }: { value: number; digits?: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  const reduced = useReducedMotion();

  useEffect(() => {
    const el = ref.current;
    if (!el) {
      return;
    }
    const format = (v: number) => v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
    if (reduced || !inView) {
      el.textContent = format(reduced ? value : 0);
      return;
    }
    const controls = animate(0, value, { duration: 0.9, ease: [0.22, 1, 0.36, 1], onUpdate: (v) => (el.textContent = format(v)) });
    return () => controls.stop();
  }, [value, digits, inView, reduced]);

  return <span ref={ref} className={className} />;
}
