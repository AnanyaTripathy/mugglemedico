import { YearGrid } from "@/components/custom/year-grid"
import type { PaperIndexEntry } from "@/lib/types"

interface EraBlockProps {
  label: string
  papers: PaperIndexEntry[]
}

export function EraBlock({ label, papers }: EraBlockProps) {
  if (papers.length === 0) return null

  return (
    <div className="mb-10">
      <div className="mb-4 border-l-[3px] border-blue pl-3 text-[13px] font-semibold tracking-[0.2px] text-ink-3">
        {label}
      </div>
      <YearGrid papers={papers} />
    </div>
  )
}
