import type { Metadata } from "next"

import { ProgressTable } from "@/components/custom/progress-table"
import { getAnswerKeys } from "@/lib/papers"

export const metadata: Metadata = {
  title: "Your Progress — MuggleMedico",
}

export default function ProgressPage() {
  return (
    <section className="mx-auto max-w-[1120px] px-6 py-[60px] max-[600px]:px-4 max-[600px]:py-10">
      <div className="mb-9">
        <div className="mb-[10px] text-[12px] font-semibold tracking-[0.5px] text-blue uppercase">
          Your Progress
        </div>
        <h2 className="mb-[10px] text-[28px] font-bold tracking-[-0.5px] text-ink max-[600px]:text-[22px]">
          Paper and Subject Scores
        </h2>
        <p className="max-w-[520px] text-[15px] text-ink-3">
          Attempted, correct and accuracy for every paper you have tried. Saved
          on this device only.
        </p>
      </div>
      <ProgressTable papers={getAnswerKeys()} />
    </section>
  )
}
