"use client"

import Image from "next/image"

import { OptionButtons } from "@/components/custom/option-buttons"
import { ZoomImage } from "@/components/custom/zoom-image"
import type { CorrectOption, Question } from "@/lib/types"

interface QuestionCardProps {
  question: Question
  total: number
  labels: string[]
  picked: number | undefined
  onPick: (option: number) => void
}

function answerLabel(correct: CorrectOption, labels: string[]) {
  if (correct === null) return ""
  const options = Array.isArray(correct) ? correct : [correct]
  return options.map((option) => labels[option - 1]).join(" or ")
}

export function QuestionCard({
  question,
  total,
  labels,
  picked,
  onPick,
}: QuestionCardProps) {
  const answered = picked !== undefined

  return (
    <div
      id="question-card"
      className="mb-5 rounded-card border border-border bg-surface p-8 shadow-sm"
    >
      <div className="mb-4 text-[11px] font-semibold tracking-[0.5px] text-ink-4 uppercase">
        Question {question.number} of {total}
      </div>

      {question.unavailable ? (
        <div className="rounded-lg border border-border bg-surface-1 px-4 py-[14px] text-[14px] leading-[1.6] text-ink-2">
          <div className="font-semibold text-ink">
            Question {question.number} is not available
          </div>
          {question.unavailable}
        </div>
      ) : (
        <>
          {/* crops are printed black on white, so this stays white in dark mode;
              on phones it widens into the card padding to keep the text readable */}
          <div className="mb-6 rounded-lg bg-white p-2 max-[600px]:-mx-5 max-[600px]:p-1">
            <ZoomImage
              src={question.image}
              alt={`Question ${question.number}`}
              width={question.width}
              height={question.height}
            >
              <Image
                src={question.image}
                alt={`Question ${question.number}`}
                width={question.width}
                height={question.height}
                // never shown larger than it was cropped
                style={{ maxWidth: question.width }}
                className="h-auto w-full"
                priority
              />
            </ZoomImage>
          </div>

          {question.correct === null ? (
            <div className="rounded-lg border border-border bg-surface-1 px-4 py-[14px] text-[14px] leading-[1.6] text-ink-2">
              <div className="font-semibold text-ink">No valid answer</div>
              {question.note}
            </div>
          ) : (
            <OptionButtons
              labels={labels}
              correct={question.correct}
              picked={picked}
              onPick={onPick}
            />
          )}

          {answered && question.correct !== null && (
            <div
              role="status"
              className="mt-4 rounded-lg border border-ok bg-ok-soft px-4 py-[14px] text-[14px] font-medium text-ok-ink"
            >
              ✓ Correct answer: {answerLabel(question.correct, labels)}
            </div>
          )}
        </>
      )}
    </div>
  )
}
