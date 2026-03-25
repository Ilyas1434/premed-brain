"use client";

import React, { useState } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { AppState, DailyTask } from "@/lib/types";
import { todayStr, daysUntil, phaseLabel } from "@/lib/utils";
import { updateDailyTask, addDailyTask } from "@/lib/storage";

interface TodayPanelProps {
  state: AppState;
  setState: (s: AppState) => void;
}

export default function TodayPanel({ state, setState }: TodayPanelProps) {
  const today = todayStr();
  let todayTask = state.dailyTasks.find((t) => t.date === today);

  if (!todayTask) {
    const newTask: Omit<DailyTask, "id"> = {
      phase: state.currentPhase,
      date: today,
      carsTarget: 3,
      carsCompleted: 0,
      ankiTarget: 150,
      ankiCompleted: 0,
      uworldTarget: 40,
      uworldCompleted: 0,
      studyMinutes: 0,
      notes: "",
      completed: false,
    };
    const newState = addDailyTask(state, newTask);
    setState(newState);
    todayTask = newState.dailyTasks.find((t) => t.date === today)!;
  }

  const [notes, setNotes] = useState(todayTask.notes);

  const handleUpdate = (field: string, value: number | string | boolean) => {
    if (!todayTask) return;
    const updated = updateDailyTask(state, todayTask.id, { [field]: value });
    setState(updated);
  };

  const handleNoteSave = () => {
    if (!todayTask) return;
    const updated = updateDailyTask(state, todayTask.id, { notes });
    setState(updated);
  };

  const daysLeft = daysUntil(state.examDate);

  const tasks = [
    {
      label: "CARS Passages",
      completed: todayTask.carsCompleted,
      target: todayTask.carsTarget,
      field: "carsCompleted",
      color: "bg-accent-cyan",
    },
    {
      label: "Anki Reviews",
      completed: todayTask.ankiCompleted,
      target: todayTask.ankiTarget,
      field: "ankiCompleted",
      color: "bg-success",
    },
    {
      label: "UWorld Questions",
      completed: todayTask.uworldCompleted,
      target: todayTask.uworldTarget,
      field: "uworldCompleted",
      color: "bg-warning",
    },
    {
      label: "Study Time",
      completed: todayTask.studyMinutes,
      target: 360,
      field: "studyMinutes",
      color: "bg-accent-blue",
      unit: "min",
    },
  ];

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Today&apos;s Tasks</CardTitle>
          <div className="flex items-center gap-3">
            <span className="font-mono text-xs text-text-muted">{today}</span>
            <div className="rounded bg-bg-elevated px-2 py-0.5">
              <span className="font-mono text-xs font-bold text-error">{daysLeft}d</span>
              <span className="font-mono text-[10px] text-text-dim ml-1">left</span>
            </div>
          </div>
        </div>
        <p className="font-mono text-xs text-warning">{phaseLabel(state.currentPhase)}</p>
      </CardHeader>
      <CardContent className="space-y-3">
        {tasks.map((task) => {
          const pct = Math.min(100, Math.round((task.completed / task.target) * 100));
          const isDone = task.completed >= task.target;
          return (
            <div key={task.label} className="space-y-1">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Checkbox
                    checked={isDone}
                    onCheckedChange={() => {
                      if (!isDone) {
                        handleUpdate(task.field, task.target);
                      }
                    }}
                  />
                  <span className={`font-mono text-xs ${isDone ? "text-text-dim line-through" : "text-text-primary"}`}>
                    {task.label}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <Input
                    type="number"
                    value={task.completed}
                    onChange={(e) => handleUpdate(task.field, parseInt(e.target.value) || 0)}
                    className="h-6 w-14 text-center text-xs px-1"
                  />
                  <span className="font-mono text-[10px] text-text-dim">
                    / {task.target}{task.unit ? ` ${task.unit}` : ""}
                  </span>
                  <span className={`font-mono text-[10px] font-bold ${isDone ? "text-success" : "text-text-muted"}`}>
                    {pct}%
                  </span>
                </div>
              </div>
              <Progress value={pct} indicatorClassName={task.color} className="h-1.5" />
            </div>
          );
        })}

        <div className="pt-2 border-t border-border">
          <div className="flex gap-2">
            <Input
              placeholder="Quick note..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleNoteSave()}
              className="text-xs h-7"
            />
            <Button size="sm" variant="outline" onClick={handleNoteSave} className="h-7 text-xs px-2">
              Save
            </Button>
          </div>
          {todayTask.notes && (
            <p className="mt-1 font-mono text-[10px] text-text-dim italic">{todayTask.notes}</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
