"use client";

import React from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { AppState } from "@/lib/types";
import { daysUntil, formatDate } from "@/lib/utils";
import { toggleMilestone } from "@/lib/storage";

interface MilestonesPanelProps {
  state: AppState;
  setState: (s: AppState) => void;
}

export default function MilestonesPanel({ state, setState }: MilestonesPanelProps) {
  const sortedMilestones = [...state.milestones].sort(
    (a, b) => new Date(a.date).getTime() - new Date(b.date).getTime()
  );

  const handleToggle = (id: string) => {
    const updated = toggleMilestone(state, id);
    setState(updated);
  };

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  // Find current position in timeline
  const nextMilestoneIdx = sortedMilestones.findIndex(
    (m) => new Date(m.date) >= today && !m.completed
  );

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Milestones</CardTitle>
          <span className="font-mono text-[10px] text-text-dim">
            {sortedMilestones.filter((m) => m.completed).length}/{sortedMilestones.length} done
          </span>
        </div>
      </CardHeader>
      <CardContent>
        <div className="relative">
          {/* Timeline line */}
          <div className="absolute left-[7px] top-2 bottom-2 w-px bg-border" />

          <div className="space-y-3">
            {sortedMilestones.map((milestone, idx) => {
              const days = daysUntil(milestone.date);
              const isPast = days < 0;
              const isNext = idx === nextMilestoneIdx;
              const isCurrent = days === 0;

              return (
                <div
                  key={milestone.id}
                  className="relative flex items-start gap-3 pl-0 cursor-pointer group"
                  onClick={() => handleToggle(milestone.id)}
                >
                  {/* Timeline dot */}
                  <div
                    className={`relative z-10 mt-0.5 h-[15px] w-[15px] rounded-full border-2 flex-shrink-0 transition-colors ${
                      milestone.completed
                        ? "bg-success border-success"
                        : isNext
                        ? "bg-accent-cyan/30 border-accent-cyan animate-pulse-slow"
                        : isCurrent
                        ? "bg-warning/30 border-warning"
                        : isPast
                        ? "bg-error/30 border-error"
                        : "bg-bg-elevated border-border-bright"
                    }`}
                  >
                    {milestone.completed && (
                      <svg className="w-full h-full p-0.5" viewBox="0 0 10 10" fill="none">
                        <path d="M2 5L4 7L8 3" stroke="#0a0e1a" strokeWidth="2" strokeLinecap="round" />
                      </svg>
                    )}
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between">
                      <span
                        className={`font-mono text-xs ${
                          milestone.completed
                            ? "text-text-dim line-through"
                            : isNext
                            ? "text-accent-cyan font-bold"
                            : "text-text-primary"
                        }`}
                      >
                        {milestone.name}
                      </span>
                      <span
                        className={`font-mono text-[10px] ${
                          milestone.completed
                            ? "text-success"
                            : days <= 0
                            ? "text-error"
                            : days <= 7
                            ? "text-warning"
                            : "text-text-dim"
                        }`}
                      >
                        {milestone.completed ? "Done" : days === 0 ? "Today" : days > 0 ? `${days}d` : `${Math.abs(days)}d ago`}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[9px] text-text-dim">{formatDate(milestone.date)}</span>
                      <span className="font-mono text-[9px] text-text-dim">Phase {milestone.phase}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
