import { EraBlock } from "@/components/custom/era-block"
import type { PaperIndexEntry } from "@/lib/types"

const NEET_ERA_FROM = 2016

export function Archive({ papers }: { papers: PaperIndexEntry[] }) {
  const neet = papers.filter((paper) => paper.year >= NEET_ERA_FROM)
  const aipmt = papers.filter((paper) => paper.year < NEET_ERA_FROM)

  return (
    <section
      id="archive"
      className="mx-auto max-w-[1120px] px-6 py-[60px] max-[600px]:px-4 max-[600px]:py-10"
    >
      <div className="mb-9">
        <div className="mb-[10px] text-[12px] font-semibold tracking-[0.5px] text-blue uppercase">
          Year-wise Archive
        </div>
        <h2 className="mb-[10px] text-[28px] font-bold tracking-[-0.5px] text-ink max-[600px]:text-[22px]">
          All Previous Year Papers
        </h2>
        <p className="max-w-[520px] text-[15px] text-ink-3">
          Every official AIPMT and NEET paper from 2000 to 2026, exactly as
          published.
        </p>
      </div>
      <EraBlock label="NEET Era (2016–2026)" papers={neet} />
      <EraBlock label="AIPMT Era (2000–2015)" papers={aipmt} />
    </section>
  )
}
