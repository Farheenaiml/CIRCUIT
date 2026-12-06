/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0B0B0C",
        surface: "#141416",
        card: "#1C1C1F",
        elevated: "#252528",
        line: "#303034",
        "line-soft": "#232326",
        fg: "#F5F5F4",
        fg2: "#A1A1AA",
        muted: "#71717A",
        amber: { DEFAULT: "#D4A24C", bg: "#292112" },
        crit: { DEFAULT: "#C0504D", bg: "#2A1414" },
        ok: { DEFAULT: "#6FA58A", bg: "#13231B" },
        info: { DEFAULT: "#7CB3D8", bg: "#13202E" },
      },
      fontFamily: {
        sans: ["Geist", "Inter", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      borderRadius: { sm: "4px", md: "6px", lg: "8px" },
      keyframes: {
        shimmer: { "100%": { transform: "translateX(100%)" } },
        "grid-pan": { "0%": { backgroundPosition: "0 0" }, "100%": { backgroundPosition: "48px 48px" } },
        "scan": { "0%": { transform: "translateX(-100%)" }, "100%": { transform: "translateX(100%)" } },
      },
      animation: {
        shimmer: "shimmer 1.6s infinite",
        "grid-pan": "grid-pan 18s linear infinite",
        scan: "scan 6s ease-in-out infinite",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
