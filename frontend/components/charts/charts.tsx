"use client";

import {
  ResponsiveContainer, LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip as RTooltip, PieChart, Pie, Cell, Legend,
} from "recharts";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";

const AXIS = { fontSize: 11, fill: "#737373" } as const;
const GRID = "#f0f0f0";

function ChartTooltip({ active, payload, label, unit }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-white px-3 py-2 text-xs card-shadow">
      <p className="font-medium text-muted-foreground mb-1">{label}</p>
      {payload.map((p: any) => (
        <p key={p.dataKey} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.payload?.fill }} />
          <span className="text-muted-foreground">{p.name}:</span>
          <span className="font-semibold">{typeof p.value === "number" ? p.value.toFixed(2) : p.value}{unit}</span>
        </p>
      ))}
    </div>
  );
}

export function LatencyChart({ data }: { data: { minute: number; p50: number; p95: number; p99: number }[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Latency percentiles</CardTitle>
        <CardDescription>p50 / p95 / p99 response time over time</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="minute" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}m`} />
              <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}ms`} />
              <RTooltip content={<ChartTooltip unit="ms" />} />
              <Line type="monotone" dataKey="p50" stroke="#0ea5e9" strokeWidth={2} dot={false} name="p50" />
              <Line type="monotone" dataKey="p95" stroke="#f59e0b" strokeWidth={2} dot={false} name="p95" />
              <Line type="monotone" dataKey="p99" stroke="#f43f5e" strokeWidth={2} dot={false} name="p99" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

export function ThroughputChart({ data }: { data: { concurrent: number; rps: number; errorRate: number }[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Throughput vs concurrency</CardTitle>
        <CardDescription>Requests per second under increasing load</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="rps" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#22c55e" stopOpacity={0.25} />
                  <stop offset="100%" stopColor="#22c55e" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="concurrent" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}`} />
              <YAxis tick={AXIS} tickLine={false} axisLine={false} />
              <RTooltip content={<ChartTooltip unit=" rps" />} />
              <Area type="monotone" dataKey="rps" stroke="#22c55e" strokeWidth={2} fill="url(#rps)" name="rps" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

export function CategoryDonut({
  data, colors,
}: { data: { category: string; count: number }[]; colors: Record<string, string> }) {
  const total = data.reduce((s, d) => s + d.count, 0);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Category distribution</CardTitle>
        <CardDescription>{total} project{total === 1 ? "" : "s"} analyzed</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-56">
          {total === 0 ? (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">No data yet</div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data} dataKey="count" nameKey="category" innerRadius={55} outerRadius={85} paddingAngle={2} strokeWidth={0}>
                  {data.map((d) => (
                    <Cell key={d.category} fill={colors[d.category] || "#94a3b8"} />
                  ))}
                </Pie>
                <RTooltip content={<ChartTooltip />} />
                <Legend
                  iconType="circle" iconSize={8}
                  formatter={(v: string) => <span style={{ fontSize: 11, color: "#525252" }}>{v}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function MetricBarChart({ data }: { data: { name: string; value: number; fill: string }[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Key metrics</CardTitle>
        <CardDescription>Measured values by category</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, left: 8, bottom: 0 }}>
              <CartesianGrid stroke={GRID} horizontal={false} />
              <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey="name" tick={{ ...AXIS, width: 110 }} tickLine={false} axisLine={false} width={110} />
              <RTooltip content={<ChartTooltip />} />
              <Bar dataKey="value" radius={[0, 4, 4, 0]} name="Value">
                {data.map((d) => (
                  <Cell key={d.name} fill={d.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

export function RadarProfile({ data }: { data: { subject: string; value: number }[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Code quality profile</CardTitle>
        <CardDescription>Normalized scores (0–100)</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
              <CartesianGrid stroke={GRID} />
              <XAxis dataKey="subject" tick={AXIS} tickLine={false} axisLine={false} />
              <YAxis domain={[0, 100]} tick={AXIS} tickLine={false} axisLine={false} />
              <RTooltip content={<ChartTooltip />} />
              <Line type="monotone" dataKey="value" stroke="#6366f1" strokeWidth={2} dot={{ r: 4 }} name="Score" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}
