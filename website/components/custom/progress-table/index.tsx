"use client"

import * as React from "react"
import Link from "next/link"

import {
  getProgress,
  getServerProgress,
  resetAll,
  resetPaper,
  scorePaper,
  subscribeProgress,
  type Score,
} from "@/lib/progress"
import { SUBJECT_LABELS, type PaperAnswerKey } from "@/lib/types"

const smallButton =
  "cursor-pointer rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue"

const cell = "px-4 py-[10px] text-right tabular-nums max-[600px]:px-2"
const firstCell = "px-4 py-[10px] text-left max-[600px]:px-3"

function accuracy(score: Score) {
  return score.accuracy === null ? "–" : `${score.accuracy}%`
}

export function ProgressTable({ papers }: { papers: PaperAnswerKey[] }) {
  const progress = React.useSyncExternalStore(
    subscribeProgress,
    getProgress,
    getServerProgress
  )

  const rows = papers
    .map((paper) => ({ paper, score: scorePaper(paper, progress[paper.id]) }))
    .filter((row) => row.score.attempted > 0)

  if (rows.length === 0) {
    return (
      <div className="rounded-card border border-border bg-surface p-8 text-center shadow-sm">
        <p className="mb-5 text-[15px] text-ink-3">
          No questions attempted yet. Pick a paper and start solving.
        </p>
        <Link
          href="/papers/"
          className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-blue px-6 py-3 text-[14px] font-semibold text-white no-underline shadow-[0_2px_8px_rgba(26,110,245,0.3)] transition-all hover:-translate-y-px hover:bg-blue-dark hover:shadow-[0_4px_16px_rgba(26,110,245,0.35)] active:translate-y-0"
        >
          Browse papers
        </Link>
      </div>
    )
  }

  const attempted = rows.reduce((sum, row) => sum + row.score.attempted, 0)
  const correct = rows.reduce((sum, row) => sum + row.score.correct, 0)
  const totals = [
    { value: String(attempted), label: "Attempted" },
    { value: String(correct), label: "Correct" },
    {
      value: `${Math.round((correct / attempted) * 100)}%`,
      label: "Accuracy",
    },
  ]

  return (
    <div>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div className="flex gap-8">
          {totals.map((total) => (
            <div key={total.label}>
              <div className="text-[24px] font-bold tracking-[-0.5px] text-ink">
                {total.value}
              </div>
              <div className="mt-[2px] text-[12px] text-ink-3">
                {total.label}
              </div>
            </div>
          ))}
        </div>
        <button
          type="button"
          className={smallButton}
          onClick={() => {
            if (window.confirm("Clear your answers for every paper?")) {
              resetAll()
            }
          }}
        >
          Reset all progress
        </button>
      </div>

      {rows.map(({ paper, score }) => (
        <div
          key={paper.id}
          className="mb-5 overflow-hidden rounded-card border border-border bg-surface shadow-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-[14px] max-[600px]:px-3">
            <Link
              href={`/papers/${paper.id}/`}
              className="text-[15px] font-semibold text-ink no-underline transition-colors hover:text-blue"
            >
              {paper.title}
            </Link>
            <button
              type="button"
              className={smallButton}
              onClick={() => {
                if (
                  window.confirm(`Clear all your answers for ${paper.title}?`)
                ) {
                  resetPaper(paper.id)
                }
              }}
            >
              Reset paper
            </button>
          </div>
          <table className="w-full border-collapse text-[14px] text-ink-2">
            <thead>
              <tr className="bg-surface-1 text-[11px] font-semibold tracking-[0.5px] text-ink-4 uppercase">
                <th className={`${firstCell} font-semibold`}>Subject</th>
                <th className={`${cell} font-semibold`}>Attempted</th>
                <th className={`${cell} font-semibold`}>Correct</th>
                <th className={`${cell} font-semibold`}>Accuracy</th>
              </tr>
            </thead>
            <tbody>
              {score.subjects.map(({ subject, total, score: subjectScore }) => (
                <tr key={subject} className="border-t border-border">
                  <td className={firstCell}>{SUBJECT_LABELS[subject]}</td>
                  <td className={cell}>
                    {subjectScore.attempted}
                    <span className="text-ink-4"> / {total}</span>
                  </td>
                  <td className={cell}>{subjectScore.correct}</td>
                  <td className={cell}>{accuracy(subjectScore)}</td>
                </tr>
              ))}
              <tr className="border-t border-border font-semibold text-ink">
                <td className={firstCell}>Total</td>
                <td className={cell}>
                  {score.attempted}
                  <span className="font-normal text-ink-4">
                    {" "}
                    / {score.total}
                  </span>
                </td>
                <td className={cell}>{score.correct}</td>
                <td className={cell}>{accuracy(score)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      ))}
    </div>
  )
}
