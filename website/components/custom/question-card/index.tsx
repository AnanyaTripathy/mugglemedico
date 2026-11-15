"use client"

import Image from "next/image"

import { OptionButtons } from "@/components/custom/option-buttons"
import { isCorrect } from "@/lib/progress"
import { cn } from "@/lib/utils"
import type { CorrectOption, Question } from "@/lib/types"

interface QuestionCardProps {
  question: Question
  total: number
  picked: number | undefined
  onPick: (option: number) => void
}

function answerLabel(correct: CorrectOption) {
  if (correct === null) return ""
  return Array.isArray(correct) ? correct.join(" or ") : String(correct)
}

export function QuestionCard({
  question,
  total,
  picked,
  onPick,
}: QuestionCardProps) {
  const answered = picked !== undefined
  const right = answered && isCorrect(question.correct, picked)

  return (
    <div
      id="question-card"
      className="mb-5 scroll-mt-[76px] rounded-card border border-border bg-surface p-8 shadow-sm"
    >
      <div className="mb-4 text-[11px] font-semibold tracking-[0.5px] text-ink-4 uppercase">
        Question {question.number} of {total}
      </div>

      {question.image ? (
        // question crops are printed black on white, so the card stays white
        <div className="mb-6 rounded-lg bg-white p-3">
          <Image
            src={question.image}
            alt={`Question ${question.number}`}
            width={question.width ?? 800}
            height={question.height ?? 400}
            className="h-auto w-full"
            priority
          />
        </div>
      ) : (
        <div className="mb-6">
          <div className="text-[15px] leading-[1.75] text-ink">
            {question.text}
          </div>
          {question.options && (
            <ol className="mt-3 flex flex-col gap-1 text-[14px] leading-[1.5] text-ink-2">
              {question.options.map((option, index) => (
                <li key={option}>
                  ({index + 1}) {option}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}

      <OptionButtons
        correct={question.correct}
        picked={picked}
        onPick={onPick}
      />

      {question.correct === null && (
        <div className="mt-4 rounded-lg border border-border bg-surface-1 px-4 py-[14px] text-[14px] font-medium text-ink-3">
          This question was dropped from the official answer key.
        </div>
      )}

      {answered && (
        <div
          role="status"
          className={cn(
            "mt-4 rounded-lg border px-4 py-[14px] text-[14px] font-medium",
            right
              ? "border-ok bg-ok-soft text-ok-ink"
              : "border-bad bg-bad-soft text-bad-ink"
          )}
        >
          {right
            ? `✓ Correct answer: ${answerLabel(question.correct)}`
            : `✗ Wrong. Correct answer: ${answerLabel(question.correct)}`}
        </div>
      )}
    </div>
  )
}
