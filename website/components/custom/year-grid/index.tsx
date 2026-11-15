import { YearCard } from "@/components/custom/year-card"
import type { PaperIndexEntry } from "@/lib/types"

export function YearGrid({ papers }: { papers: PaperIndexEntry[] }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-[10px] max-[600px]:grid-cols-[repeat(auto-fill,minmax(130px,1fr))]">
      {papers.map((paper) => (
        <YearCard key={paper.id} paper={paper} />
      ))}
    </div>
  )
}
