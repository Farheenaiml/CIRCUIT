import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

const dtf = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const df = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });

export const fmtDateTime = (iso: string | null | undefined) => (iso ? `${dtf.format(new Date(iso))} UTC` : "—");
export const fmtDate = (iso: string | null | undefined) => (iso ? df.format(new Date(iso)) : "—");
export const fmtNum = (n: number | null | undefined, digits = 1) =>
  n === null || n === undefined ? "—" : n.toLocaleString("en-US", { maximumFractionDigits: digits });

export const imageSrc = (key: string) => `/images/${key}.jpg`;

export const COLORS = {
  bg: "#0B0B0C", surface: "#141416", card: "#1C1C1F", elevated: "#252528", line: "#303034",
  fg: "#F5F5F4", fg2: "#A1A1AA", muted: "#71717A", amber: "#D4A24C", crit: "#C0504D", ok: "#6FA58A", info: "#7CB3D8",
};

export const CHART_SERIES_COLORS = [COLORS.fg, COLORS.amber, COLORS.ok, COLORS.info, COLORS.fg2, COLORS.crit];

export const sensorName = (sensors: { key: string; name: string }[], key: string) => sensors.find((s) => s.key === key)?.name ?? key;
