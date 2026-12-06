import { useMemo } from "react";
import ReactECharts from "echarts-for-react";
import * as echarts from "echarts";
import { motion, useReducedMotion } from "framer-motion";
import { COLORS, CHART_SERIES_COLORS } from "@/lib/utils";

export interface ChartChannel {
  key: string;
  name: string;
  unit: string;
  values: (number | null)[];
  color?: string;
  band?: [number, number];
  threshold?: number;
}

export interface ChartInterval { start: string; end: string; label: "normal" | "abnormal" | "shutdown" }
export interface ChartMarker { at: string; label: string; tone?: "crit" | "amber" | "muted" }

interface SensorChartProps {
  timestamps: string[];
  channels: ChartChannel[];
  intervals?: ChartInterval[];
  markers?: ChartMarker[];
  height?: number;
  group?: string;
  compact?: boolean;
  testId: string;
}

const MONO = "JetBrains Mono, monospace";
const TONE = { crit: COLORS.crit, amber: COLORS.amber, muted: COLORS.muted };

function buildOption(p: SensorChartProps, reduced: boolean) {
  const units = Array.from(new Set(p.channels.map((c) => c.unit))).slice(0, 2);
  return {
    useUTC: true,
    animation: !reduced,
    animationDuration: 1100,
    animationEasing: "cubicOut",
    grid: { left: 52, right: units.length > 1 ? 52 : 18, top: p.compact ? 14 : 30, bottom: p.compact ? 24 : 30 },
    tooltip: {
      trigger: "axis",
      backgroundColor: COLORS.card,
      borderColor: COLORS.line,
      textStyle: { color: COLORS.fg, fontFamily: MONO, fontSize: 11 },
      axisPointer: { type: "line", lineStyle: { color: COLORS.muted, type: "dashed" } },
      valueFormatter: (v: number) => (typeof v === "number" ? v.toFixed(2) : "—"),
    },
    legend: p.compact || p.channels.length < 2 ? undefined : {
      top: 0, left: 56, icon: "rect", itemWidth: 10, itemHeight: 2, textStyle: { color: COLORS.fg2, fontSize: 11 },
    },
    xAxis: {
      type: "time",
      name: "UTC",
      nameLocation: "end",
      nameTextStyle: { color: COLORS.muted, fontFamily: MONO, fontSize: 9 },
      axisLine: { lineStyle: { color: COLORS.line } },
      axisTick: { show: false },
      axisLabel: { color: COLORS.muted, fontFamily: MONO, fontSize: 10, hideOverlap: true },
      splitLine: { show: false },
    },
    yAxis: units.map((u, i) => ({
      type: "value",
      scale: true,
      name: u,
      position: i === 0 ? "left" : "right",
      nameTextStyle: { color: COLORS.muted, fontFamily: MONO, fontSize: 10, align: i === 0 ? "right" : "left" },
      axisLabel: { color: COLORS.muted, fontFamily: MONO, fontSize: 10 },
      splitLine: { show: i === 0, lineStyle: { color: "#232326" } },
    })),
    series: p.channels.map((c, i) => ({
      name: `${c.name} (${c.unit})`,
      type: "line",
      yAxisIndex: Math.max(0, units.indexOf(c.unit)),
      showSymbol: false,
      sampling: "lttb",
      lineStyle: { width: 1.5, color: c.color ?? CHART_SERIES_COLORS[i % CHART_SERIES_COLORS.length] },
      itemStyle: { color: c.color ?? CHART_SERIES_COLORS[i % CHART_SERIES_COLORS.length] },
      emphasis: { disabled: true },
      data: p.timestamps.map((t, j) => [t, c.values[j]]),
      markArea: i === 0 && p.intervals?.length ? {
        silent: true,
        data: p.intervals.map((iv) => [
          { xAxis: iv.start, itemStyle: { color: iv.label === "abnormal" ? "rgba(192,80,77,0.12)" : iv.label === "shutdown" ? "rgba(113,113,122,0.14)" : "rgba(111,165,138,0.06)" } },
          { xAxis: iv.end },
        ]),
      } : undefined,
      markLine: {
        silent: true,
        symbol: "none",
        animation: false,
        label: { color: COLORS.muted, fontFamily: MONO, fontSize: 9.5 },
        data: [
          ...(c.band ? c.band.map((y) => ({ yAxis: y, lineStyle: { color: "#3a3a3f", type: "dashed", width: 1 }, label: { show: false } })) : []),
          ...(c.threshold !== undefined ? [{ yAxis: c.threshold, lineStyle: { color: COLORS.crit, type: "dashed", width: 1 }, label: { formatter: "THRESHOLD", position: "insideEndTop", color: COLORS.crit } }] : []),
          ...(i === 0 ? (p.markers ?? []).map((m) => ({
            xAxis: m.at,
            lineStyle: { color: TONE[m.tone ?? "muted"], type: "solid", width: 1 },
            label: { formatter: m.label, position: "insideEndTop", color: TONE[m.tone ?? "muted"] },
          })) : []),
        ],
      },
    })),
  };
}

export function SensorChart(props: SensorChartProps) {
  const reduced = !!useReducedMotion();
  const option = useMemo(() => buildOption(props, reduced), [props, reduced]);
  return (
    <motion.div
      data-testid={props.testId}
      initial={{ opacity: 0, clipPath: "inset(0 100% 0 0)" }}
      animate={{ opacity: 1, clipPath: "inset(0 0% 0 0)" }}
      transition={{ duration: reduced ? 0 : 0.8, ease: [0.22, 1, 0.36, 1] }}
    >
      <ReactECharts
        option={option}
        notMerge
        lazyUpdate
        style={{ height: props.height ?? 240, width: "100%" }}
        opts={{ renderer: "canvas" }}
        onChartReady={(chart: echarts.ECharts) => {
          if (props.group) {
            (chart as unknown as { group: string }).group = props.group;
            echarts.connect(props.group);
          }
        }}
      />
    </motion.div>
  );
}
