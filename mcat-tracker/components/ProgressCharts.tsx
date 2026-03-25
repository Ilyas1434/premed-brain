"use client";

import React, { useState } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar, AreaChart, Area, RadarChart, PolarGrid, PolarAngleAxis,
  PolarRadiusAxis, Radar, Legend,
} from "recharts";
import { AppState } from "@/lib/types";

interface ProgressChartsProps {
  state: AppState;
}

const chartColors = {
  cyan: "#00d4ff",
  success: "#00ff88",
  warning: "#ffaa00",
  error: "#ff4466",
  blue: "#3b82f6",
  purple: "#a855f7",
  grid: "#1e2a3a",
  text: "#8892a6",
  bg: "#131823",
};

type ChartTab = "fl" | "hours" | "completion" | "radar";

export default function ProgressCharts({ state }: ProgressChartsProps) {
  const [activeTab, setActiveTab] = useState<ChartTab>("fl");

  // FL Score data
  const flData = state.fullLengths.map((fl) => ({
    name: fl.name.replace("Blueprint ", "BP"),
    date: fl.date,
    total: fl.total,
    cp: fl.cp,
    cars: fl.cars,
    bb: fl.bb,
    ps: fl.ps,
  }));

  // Weekly study hours
  const weeklyData = (() => {
    const weeks: Record<string, number> = {};
    state.dailyTasks.forEach((t) => {
      const d = new Date(t.date);
      const weekStart = new Date(d);
      weekStart.setDate(d.getDate() - d.getDay());
      const key = weekStart.toISOString().split("T")[0];
      weeks[key] = (weeks[key] || 0) + t.studyMinutes / 60;
    });
    return Object.entries(weeks)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([week, hours]) => ({
        week: new Date(week).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
        hours: Math.round(hours * 10) / 10,
      }));
  })();

  // Daily completion rate
  const completionData = state.dailyTasks.slice(-14).map((t) => {
    const totalTarget = t.carsTarget + t.ankiTarget + t.uworldTarget;
    const totalDone = t.carsCompleted + t.ankiCompleted + t.uworldCompleted;
    const rate = totalTarget > 0 ? Math.round((totalDone / totalTarget) * 100) : 0;
    return {
      date: new Date(t.date).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
      rate: Math.min(100, rate),
    };
  });

  // Radar data - latest FL or averages
  const latestFL = state.fullLengths[state.fullLengths.length - 1];
  const radarData = latestFL
    ? [
        { section: "C/P", score: latestFL.cp, target: state.targetScores.cp },
        { section: "CARS", score: latestFL.cars, target: state.targetScores.cars },
        { section: "B/B", score: latestFL.bb, target: state.targetScores.bb },
        { section: "P/S", score: latestFL.ps, target: state.targetScores.ps },
      ]
    : [];

  const tabs: { key: ChartTab; label: string }[] = [
    { key: "fl", label: "FL Scores" },
    { key: "hours", label: "Study Hours" },
    { key: "completion", label: "Completion" },
    { key: "radar", label: "Sections" },
  ];

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    return (
      <div className="rounded border border-border bg-bg-elevated p-2 shadow-lg">
        <p className="font-mono text-xs text-text-primary mb-1">{label}</p>
        {payload.map((entry: any, i: number) => (
          <p key={i} className="font-mono text-[10px]" style={{ color: entry.color }}>
            {entry.name}: {entry.value}
          </p>
        ))}
      </div>
    );
  };

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Progress</CardTitle>
          <div className="flex gap-1">
            {tabs.map((tab) => (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`px-2 py-0.5 rounded text-[10px] font-mono uppercase tracking-wider transition-colors ${
                  activeTab === tab.key
                    ? "bg-accent-cyan/20 text-accent-cyan"
                    : "text-text-dim hover:text-text-muted"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="h-[220px]">
          {activeTab === "fl" && (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={flData}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: chartColors.text }} />
                <YAxis domain={[490, 528]} tick={{ fontSize: 10, fill: chartColors.text }} />
                <Tooltip content={<CustomTooltip />} />
                <Line type="monotone" dataKey="total" stroke={chartColors.cyan} strokeWidth={2} dot={{ r: 4, fill: chartColors.cyan }} />
                <Line type="monotone" dataKey="cp" stroke={chartColors.error} strokeWidth={1} strokeDasharray="3 3" dot={false} />
                <Line type="monotone" dataKey="cars" stroke={chartColors.warning} strokeWidth={1} strokeDasharray="3 3" dot={false} />
                <Line type="monotone" dataKey="bb" stroke={chartColors.success} strokeWidth={1} strokeDasharray="3 3" dot={false} />
                <Line type="monotone" dataKey="ps" stroke={chartColors.purple} strokeWidth={1} strokeDasharray="3 3" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          )}

          {activeTab === "hours" && (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyData}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
                <XAxis dataKey="week" tick={{ fontSize: 10, fill: chartColors.text }} />
                <YAxis tick={{ fontSize: 10, fill: chartColors.text }} />
                <Tooltip content={<CustomTooltip />} />
                <Bar dataKey="hours" fill={chartColors.cyan} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}

          {activeTab === "completion" && (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={completionData}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: chartColors.text }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: chartColors.text }} />
                <Tooltip content={<CustomTooltip />} />
                <Area type="monotone" dataKey="rate" stroke={chartColors.success} fill={chartColors.success} fillOpacity={0.15} strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          )}

          {activeTab === "radar" && radarData.length > 0 && (
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radarData}>
                <PolarGrid stroke={chartColors.grid} />
                <PolarAngleAxis dataKey="section" tick={{ fontSize: 10, fill: chartColors.text }} />
                <PolarRadiusAxis domain={[118, 132]} tick={{ fontSize: 9, fill: chartColors.text }} />
                <Radar name="Score" dataKey="score" stroke={chartColors.cyan} fill={chartColors.cyan} fillOpacity={0.25} />
                <Radar name="Target" dataKey="target" stroke={chartColors.warning} fill={chartColors.warning} fillOpacity={0.1} strokeDasharray="5 5" />
                <Legend wrapperStyle={{ fontSize: 10 }} />
              </RadarChart>
            </ResponsiveContainer>
          )}

          {activeTab === "radar" && radarData.length === 0 && (
            <div className="h-full flex items-center justify-center">
              <p className="font-mono text-xs text-text-dim">No FL data yet</p>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
