"use client"

import * as React from "react"
import { useRouter } from "next/navigation"

import { QuestionCard } from "@/components/custom/question-card"
import { QuestionDots } from "@/components/custom/question-dots"
import { QuestionNav } from "@/components/custom/question-nav"
import {
  SubjectTabs,
  type SubjectFilter,
} from "@/components/custom/subject-tabs"
import { isCorrect, resetPaper, savePick } from "@/lib/progress"
import { SUBJECT_ORDER, type Paper } from "@/lib/types"

import { usePaperPicks } from "./use-paper-picks"

export function Practice({ paper }: { paper: Paper }) {
  const router = useRouter()
  const picks = usePaperPicks(paper.id)
  const [filter, setFilter] = React.useState<SubjectFilter>("all")
  const [index, setIndex] = React.useState(0)

  // questions that can be answered; known gaps keep their place but not a count
  const answerable = React.useMemo(
    () => paper.questions.filter((q) => !q.unavailable),
    [paper.questions]
  )
  const lastNumber = paper.questions[paper.questions.length - 1].number

  const subjects = React.useMemo(
    () =>
      SUBJECT_ORDER.map((subject) => ({
        subject,
        count: answerable.filter((q) => q.subject === subject).length,
      })).filter((entry) => entry.count > 0),
    [answerable]
  )

  const visible = React.useMemo(
    () =>
      filter === "all"
        ? paper.questions
        : paper.questions.filter((q) => q.subject === filter),
    [paper.questions, filter]
  )

  const question = visible[Math.min(index, visible.length - 1)]
  const position = visible.indexOf(question)

  const goTo = React.useCallback(
    (next: number, scroll = false) => {
      if (next < 0 || next >= visible.length) return
      setIndex(next)
      if (scroll) {
        document
          .getElementById("question-card")
          ?.scrollIntoView({ behavior: "smooth", block: "start" })
      }
    },
    [visible.length]
  )

  // fetch the next question image ahead of time
  const nextImage = visible[position + 1]?.image
  React.useEffect(() => {
    if (!nextImage) return
    const image = new window.Image()
    image.src = nextImage
  }, [nextImage])

  React.useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null
      if (target?.tagName === "INPUT" || target?.tagName === "TEXTAREA") return
      if (event.key === "ArrowRight") goTo(position + 1, true)
      if (event.key === "ArrowLeft") goTo(position - 1, true)
    }
    document.addEventListener("keydown", onKeyDown)
    return () => document.removeEventListener("keydown", onKeyDown)
  }, [goTo, position])

  function selectNumber(number: number) {
    const inView = visible.findIndex((q) => q.number === number)
    if (inView >= 0) {
      setIndex(inView)
      return
    }
    const inPaper = paper.questions.findIndex((q) => q.number === number)
    if (inPaper >= 0) {
      setFilter("all")
      setIndex(inPaper)
    }
  }

  function changeFilter(next: SubjectFilter) {
    setFilter(next)
    setIndex(0)
  }

  function reset() {
    if (window.confirm(`Clear all your answers for ${paper.title}?`)) {
      resetPaper(paper.id)
      setIndex(0)
    }
  }

  const attempted = paper.questions.filter((q) => picks[q.number] !== undefined)
  const correct = attempted.filter((q) =>
    isCorrect(q.correct, picks[q.number])
  ).length

  return (
    <div className="mx-auto max-w-[760px] px-6 py-10">
      <div className="mb-8 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => router.push("/")}
          className="flex cursor-pointer items-center gap-[6px] rounded-[7px] border-none bg-transparent px-[10px] py-[6px] font-control text-[13px] leading-[normal] font-medium text-ink-2 transition-all hover:bg-surface-1 hover:text-blue"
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
            <path d="M19 12H5M12 5l-7 7 7 7" />
          </svg>
          All papers
        </button>
        <div className="text-[20px] font-bold tracking-[-0.3px] text-ink">
          {paper.title}
        </div>
        <div className="ml-auto text-[13px] text-ink-3">
          {answerable.length} questions
        </div>
      </div>

      <SubjectTabs
        subjects={subjects}
        total={answerable.length}
        value={filter}
        onChange={changeFilter}
      />

      <QuestionDots
        items={visible.map((q) => ({
          number: q.number,
          answered: picks[q.number] !== undefined,
        }))}
        current={question.number}
        onSelect={selectNumber}
      />

      <QuestionCard
        key={question.id}
        question={question}
        total={lastNumber}
        labels={paper.optionLabels}
        picked={picks[question.number]}
        onPick={(option) => savePick(paper.id, question.number, option)}
      />

      <QuestionNav
        hasPrevious={position > 0}
        hasNext={position < visible.length - 1}
        max={lastNumber}
        onPrevious={() => goTo(position - 1, true)}
        onNext={() => goTo(position + 1, true)}
        onJump={selectNumber}
      />

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-[13px] text-ink-3">
        <span>
          {attempted.length} attempted · {correct} correct
        </span>
        <button
          type="button"
          onClick={reset}
          disabled={attempted.length === 0}
          className="cursor-pointer rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue disabled:cursor-not-allowed disabled:opacity-40"
        >
          Reset paper
        </button>
      </div>
    </div>
  )
}
