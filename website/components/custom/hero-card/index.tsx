import { FileText } from "lucide-react"

import { cn } from "@/lib/utils"

const options = [
  { letter: "A", text: "Transcription" },
  { letter: "B", text: "Replication" },
  { letter: "C", text: "Translation", correct: true },
  { letter: "D", text: "Transduction" },
]

const navButton =
  "cursor-pointer rounded-[7px] border border-border bg-surface-1 px-[14px] py-[7px] font-control text-[12px] leading-[normal] font-medium text-ink-2"

export function HeroCard() {
  return (
    <div className="relative w-full max-w-[380px] rounded-panel border border-border bg-surface p-7 shadow-lg max-[900px]:max-w-full">
      <div className="mb-4 inline-flex items-center gap-[6px] rounded-[6px] bg-blue-light px-[10px] py-1 text-[12px] font-semibold text-blue">
        <FileText className="size-[13px]" aria-hidden />
        NEET 2023 — Official Paper
      </div>
      <div className="mb-[18px] text-[14px] leading-[1.6] font-medium text-ink">
        <strong>Q 47.</strong> The process by which mRNA directs protein
        synthesis with the help of tRNA is called:
      </div>
      <div className="flex flex-col gap-2">
        {options.map((option) => (
          <div
            key={option.letter}
            className={cn(
              "flex cursor-default items-center gap-[10px] rounded-[8px] border border-border px-[14px] py-[10px] text-[13px] text-ink-2 transition-all",
              option.correct && "border-ok bg-ok-soft text-ok-ink"
            )}
          >
            <div
              className={cn(
                "flex size-6 shrink-0 items-center justify-center rounded-[6px] border border-border-2 text-[11px] font-semibold text-ink-3",
                option.correct && "border-ok bg-ok text-white"
              )}
            >
              {option.letter}
            </div>
            {option.text}
          </div>
        ))}
      </div>
      <div className="mt-5 flex items-center justify-between border-t border-border pt-4">
        <button type="button" tabIndex={-1} className={navButton}>
          ← Prev
        </button>
        <span className="text-[12px] text-ink-3">Question 47 of 180</span>
        <button type="button" tabIndex={-1} className={navButton}>
          Next →
        </button>
      </div>
    </div>
  )
}
