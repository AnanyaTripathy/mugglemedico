import Link from "next/link"

import { cn } from "@/lib/utils"
import type { PaperIndexEntry } from "@/lib/types"

const NEW_FROM_YEAR = 2025

export function YearCard({ paper }: { paper: PaperIndexEntry }) {
  const isNew = paper.year >= NEW_FROM_YEAR

  return (
    <Link
      href={`/papers/${paper.id}/`}
      className={cn(
        "relative flex cursor-pointer flex-col gap-[5px] overflow-hidden rounded-lg border border-border bg-surface px-4 py-[14px] no-underline transition-all",
        "before:absolute before:inset-0 before:bg-blue-light before:opacity-0 before:transition-opacity before:content-['']",
        "hover:-translate-y-px hover:border-blue hover:shadow-sm hover:before:opacity-100",
        isNew && "border-ok before:bg-ok-soft hover:border-ok-dark"
      )}
    >
      {isNew && (
        <div className="absolute top-2 right-2 z-[1] rounded-full bg-ok px-[6px] py-[2px] text-[9px] font-bold tracking-[0.3px] text-white">
          NEW
        </div>
      )}
      <div className="relative z-[1] text-[14px] font-semibold text-ink">
        {paper.title}
      </div>
      <div className="relative z-[1] text-[11px] text-ink-3">
        {paper.questionCount} questions
      </div>
    </Link>
  )
}
