"use client"

import { ContentParts } from "@/components/custom/content-parts"
import { isCorrect } from "@/lib/progress"
import { cn } from "@/lib/utils"
import type { ContentPart, CorrectOption } from "@/lib/types"

const OPTIONS = [1, 2, 3, 4]

interface OptionButtonsProps {
  labels: string[]
  correct: CorrectOption
  picked: number | undefined
  onPick: (option: number) => void
  // option text, when the question is shown as text
  contents?: ContentPart[][]
}

type OptionState = "idle" | "locked" | "correct" | "incorrect"

function stateFor(
  option: number,
  correct: CorrectOption,
  picked: number | undefined
): OptionState {
  if (picked === undefined) return correct === null ? "locked" : "idle"
  if (isCorrect(correct, option)) return "correct"
  if (option === picked) return "incorrect"
  return "locked"
}

export function OptionButtons({
  labels,
  correct,
  picked,
  onPick,
  contents,
}: OptionButtonsProps) {
  return (
    <div
      className={cn(
        contents ? "flex flex-col gap-[10px]" : "grid grid-cols-4 gap-[10px]"
      )}
    >
      {OPTIONS.map((option) => {
        const state = stateFor(option, correct, picked)
        const text = contents?.[option - 1]
        return (
          <button
            key={option}
            type="button"
            aria-disabled={state !== "idle"}
            aria-label={`Option ${labels[option - 1]}`}
            onClick={() => {
              if (state === "idle") onPick(option)
            }}
            className={cn(
              "flex rounded-lg border border-border bg-surface px-4 py-[13px] font-control leading-[normal] transition-all",
              text
                ? "items-start gap-3 text-left"
                : "items-center justify-center",
              state === "idle"
                ? "cursor-pointer hover:border-blue-mid hover:bg-blue-light"
                : "cursor-default",
              state === "correct" && "border-ok bg-ok-soft",
              state === "incorrect" && "border-bad bg-bad-soft"
            )}
          >
            <span
              className={cn(
                "flex size-7 shrink-0 items-center justify-center rounded-[6px] border-[1.5px] border-border-2 font-sans text-[12px] font-bold text-ink-3 transition-all",
                state === "correct" && "border-ok bg-ok text-white",
                state === "incorrect" && "border-bad bg-bad text-white"
              )}
            >
              {labels[option - 1]}
            </span>
            {text && (
              <ContentParts
                parts={text}
                className="min-w-0 pt-[3px] font-sans text-[14px] leading-[1.5] break-words text-ink-2"
              />
            )}
          </button>
        )
      })}
    </div>
  )
}
