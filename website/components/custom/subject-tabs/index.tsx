"use client"

import { cn } from "@/lib/utils"
import { SUBJECT_LABELS, type Subject } from "@/lib/types"

export type SubjectFilter = Subject | "all"

interface SubjectTabsProps {
  subjects: { subject: Subject; count: number }[]
  total: number
  value: SubjectFilter
  onChange: (value: SubjectFilter) => void
}

export function SubjectTabs({
  subjects,
  total,
  value,
  onChange,
}: SubjectTabsProps) {
  if (subjects.length < 2) return null

  const tabs: { key: SubjectFilter; label: string; count: number }[] = [
    { key: "all", label: "All", count: total },
    ...subjects.map(({ subject, count }) => ({
      key: subject,
      label: SUBJECT_LABELS[subject],
      count,
    })),
  ]

  return (
    <div className="mb-5 flex flex-wrap gap-2" role="tablist">
      {tabs.map((tab) => {
        const active = tab.key === value
        return (
          <button
            key={tab.key}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(tab.key)}
            className={cn(
              "cursor-pointer rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue",
              active && "border-blue bg-blue-light text-blue"
            )}
          >
            {tab.label}
            <span className={cn("ml-[6px] text-ink-4", active && "text-blue")}>
              {tab.count}
            </span>
          </button>
        )
      })}
    </div>
  )
}
