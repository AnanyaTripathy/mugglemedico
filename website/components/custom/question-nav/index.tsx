"use client"

import * as React from "react"

interface QuestionNavProps {
  hasPrevious: boolean
  hasNext: boolean
  max: number
  onPrevious: () => void
  onNext: () => void
  onJump: (number: number) => void
}

const navButton =
  "flex cursor-pointer items-center gap-2 rounded-lg border border-border bg-surface px-[18px] py-[10px] font-control text-[13px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue disabled:cursor-not-allowed disabled:opacity-40"

export function QuestionNav({
  hasPrevious,
  hasNext,
  max,
  onPrevious,
  onNext,
  onJump,
}: QuestionNavProps) {
  const [value, setValue] = React.useState("")

  function jump() {
    const number = parseInt(value, 10)
    if (number >= 1 && number <= max) onJump(number)
  }

  return (
    <div className="flex items-center justify-between py-4">
      <button
        type="button"
        disabled={!hasPrevious}
        onClick={onPrevious}
        className={navButton}
      >
        <svg
          width="16"
          height="16"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden
        >
          <path d="M15 18l-6-6 6-6" />
        </svg>
        Previous
      </button>
      <div className="flex items-center gap-2 text-[13px] text-ink-3">
        Go to{" "}
        <input
          type="number"
          min={1}
          max={max}
          placeholder="Q#"
          aria-label="Question number"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") jump()
          }}
          className="w-[52px] rounded-[7px] border border-border bg-surface-1 px-2 py-[6px] text-center text-[13px] leading-[normal] text-ink outline-none focus:border-blue"
        />{" "}
        <button
          type="button"
          onClick={jump}
          className="cursor-pointer rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue"
        >
          Go
        </button>
      </div>
      <button
        type="button"
        disabled={!hasNext}
        onClick={onNext}
        className={navButton}
      >
        Next
        <svg
          width="16"
          height="16"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden
        >
          <path d="M9 18l6-6-6-6" />
        </svg>
      </button>
    </div>
  )
}
