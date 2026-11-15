"use client"

import { isCorrect } from "@/lib/progress"
import { cn } from "@/lib/utils"
import type { CorrectOption } from "@/lib/types"

const OPTIONS = [1, 2, 3, 4]

interface OptionButtonsProps {
  correct: CorrectOption
  picked: number | undefined
  onPick: (option: number) => void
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

export function OptionButtons({ correct, picked, onPick }: OptionButtonsProps) {
  return (
    <div className="grid grid-cols-4 gap-[10px]">
      {OPTIONS.map((option) => {
        const state = stateFor(option, correct, picked)
        return (
          <button
            key={option}
            type="button"
            aria-disabled={state !== "idle"}
            aria-label={`Option ${option}`}
            onClick={() => {
              if (state === "idle") onPick(option)
            }}
            className={cn(
              "flex items-center justify-center rounded-lg border border-border bg-surface px-4 py-[13px] font-control leading-[normal] transition-all",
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
              {option}
            </span>
          </button>
        )
      })}
    </div>
  )
}
