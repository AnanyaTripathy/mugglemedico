"use client"

import Image from "next/image"

import { ContentParts } from "@/components/custom/content-parts"
import { OptionButtons } from "@/components/custom/option-buttons"
import { ZoomImage } from "@/components/custom/zoom-image"
import {
  PART_SCALE,
  PRINT_TO_SITE,
  type CorrectOption,
  type Question,
} from "@/lib/types"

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
  const content = question.content
  const alt = `Question ${question.number}`

  return (
    <div
      id="question-card"
      className="mb-5 rounded-card border border-border bg-surface p-8 shadow-sm"
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="text-[11px] font-semibold tracking-[0.5px] text-ink-4 uppercase">
          Question {question.number} of {total}
        </div>
        {!question.unavailable && (
          <ZoomImage
            src={question.image}
            alt={alt}
            width={question.width}
            height={question.height}
            triggerLabel={`${alt}, view original`}
            triggerClassName="cursor-pointer rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue"
          >
            View original
          </ZoomImage>
        )}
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
          {content ? (
            <div className="mb-6">
              <ContentParts
                parts={content.stem}
                className="block text-[15px] leading-[1.75] break-words text-ink"
              />
              {content.figure && (
                // figures keep their white paper, also in dark mode
                <div className="mt-4 inline-block max-w-full rounded-lg bg-white p-2">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={content.figure.src}
                    alt={`${alt}, figure`}
                    width={content.figure.width}
                    height={content.figure.height}
                    style={{
                      width: `${(content.figure.width / PART_SCALE / content.size) * PRINT_TO_SITE}em`,
                    }}
                    className="block h-auto max-w-full text-[15px]"
                  />
                </div>
              )}
            </div>
          ) : (
            // crops are printed black on white, so this stays white in dark
            // mode; on phones it widens into the card padding to stay readable
            <div className="mb-6 rounded-lg bg-white p-2 max-[600px]:-mx-5 max-[600px]:p-1">
              <ZoomImage
                src={question.image}
                alt={alt}
                width={question.width}
                height={question.height}
                triggerLabel={`${alt}, enlarge`}
              >
                <Image
                  src={question.image}
                  alt={alt}
                  width={question.width}
                  height={question.height}
                  // never shown larger than it was cropped
                  style={{ maxWidth: question.width }}
                  className="h-auto w-full"
                  priority
                />
              </ZoomImage>
            </div>
          )}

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
              contents={content?.options}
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
