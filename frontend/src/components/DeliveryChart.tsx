import { useId } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { WeeklyPoint } from "../types";
export default function DeliveryChart({ series }: { series: WeeklyPoint[] }) {
  const id = useId().replace(/:/g, "");
  return (
    <div
      className="delivery-chart"
      role="img"
      aria-label={`Weekly tickets opened and closed. Latest week: ${series.at(-1)?.opened} opened, ${series.at(-1)?.closed} closed.`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart
          data={series}
          margin={{ top: 12, right: 12, left: -24, bottom: 0 }}
        >
          <defs>
            <linearGradient id={`fill-${id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--blue)" stopOpacity={0.19} />
              <stop offset="100%" stopColor="var(--blue)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid
            strokeDasharray="3 6"
            vertical={false}
            stroke="var(--border)"
          />
          <XAxis
            dataKey="week"
            axisLine={false}
            tickLine={false}
            tickMargin={14}
            tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
          />
          <YAxis
            domain={[0, "auto"]}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--text-secondary)", fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              borderRadius: 12,
              border: "1px solid var(--border)",
              background: "var(--surface)",
              color: "var(--ink)",
              boxShadow: "var(--shadow)",
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--ink)", fontWeight: 600 }}
            cursor={{ stroke: "var(--border)", strokeDasharray: "4 4" }}
          />
          <Area
            type="monotone"
            dataKey="closed"
            name="Closed"
            stroke="var(--blue)"
            strokeWidth={2.8}
            fill={`url(#fill-${id})`}
            activeDot={{ r: 5, stroke: "var(--surface)", strokeWidth: 3 }}
            animationDuration={700}
          />
          <Line
            type="monotone"
            dataKey="opened"
            name="Opened"
            stroke="var(--chart-muted)"
            strokeWidth={2}
            strokeDasharray="5 5"
            dot={false}
            animationDuration={700}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
