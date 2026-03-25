import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function daysUntil(date: string): number {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  const target = new Date(date);
  target.setHours(0, 0, 0, 0);
  return Math.ceil((target.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
}

export function todayStr(): string {
  return new Date().toISOString().split("T")[0];
}

export function phaseLabel(phase: number): string {
  const labels: Record<number, string> = {
    1: "Phase 1: Foundation Building",
    2: "Phase 2: Content Mastery",
    3: "Phase 3: Practice & Review",
    4: "Phase 4: Full-Length Focus",
    4.5: "Phase 4.5: Final Review",
    5: "Phase 5: Exam Week",
  };
  return labels[phase] || `Phase ${phase}`;
}

export function errorTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    C: "Content Gap",
    I: "Interpretation Error",
    F: "Fatigue/Careless",
    R: "Reasoning Error",
  };
  return labels[type] || type;
}

export function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).substr(2);
}
