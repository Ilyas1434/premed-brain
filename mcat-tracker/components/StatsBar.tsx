"use client";

import React from "react";
import { AppState } from "@/lib/types";
import { daysUntil, phaseLabel } from "@/lib/utils";

interface StatsBarProps {
  state: AppState;
}

export default function StatsBar({ state }: StatsBarProps) {
  const totalStudyHours = Math.round(
    state.dailyTasks.reduce((sum, t) => sum + t.studyMinutes, 0) / 60
  );
  const totalCars = state.dailyTasks.reduce((sum, t) => sum + t.carsCompleted, 0);
  const totalUworld = state.dailyTasks.reduce((sum, t) => sum + t.uworldCompleted, 0);
  const totalAnki = state.dailyTasks.reduce((sum, t) => sum + t.ankiCompleted, 0);
  const daysStudied = state.dailyTasks.filter((t) => t.studyMinutes > 0).length;
  const avgHoursPerDay = daysStudied > 0 ? (totalStudyHours / daysStudied).toFixed(1) : "0";
  const daysLeft = daysUntil(state.examDate);

  const stats = [
    { label: "Days to MCAT", value: daysLeft.toString(), color: daysLeft < 30 ? "text-error" : "text-accent-cyan" },
    { label: "Phase", value: state.currentPhase.toString(), color: "text-warning" },
    { label: "Study Hours", value: totalStudyHours.toString(), color: "text-text-primary" },
    { label: "Avg hrs/day", value: avgHoursPerDay, color: "text-text-primary" },
    { label: "CARS Done", value: totalCars.toString(), color: "text-text-primary" },
    { label: "UWorld Qs", value: totalUworld.toString(), color: "text-text-primary" },
    { label: "Anki Cards", value: totalAnki.toString(), color: "text-text-primary" },
    { label: "FLs Taken", value: state.fullLengths.length.toString(), color: "text-text-primary" },
  ];

  return (
    <div className="w-full border-b border-border bg-bg-panel">
      <div className="flex items-center justify-between px-4 py-2">
        <div className="flex items-center gap-2">
          <div className="h-2 w-2 rounded-full bg-success animate-pulse-slow" />
          <span className="font-mono text-xs font-bold uppercase tracking-widest text-accent-cyan">
            MCAT Command Center
          </span>
          <span className="font-mono text-xs text-text-dim ml-2">
            {phaseLabel(state.currentPhase)}
          </span>
        </div>
        <div className="flex items-center gap-6">
          {stats.map((stat) => (
            <div key={stat.label} className="flex flex-col items-center">
              <span className={`font-mono text-sm font-bold ${stat.color}`}>{stat.value}</span>
              <span className="font-mono text-[10px] uppercase tracking-wider text-text-dim">
                {stat.label}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
