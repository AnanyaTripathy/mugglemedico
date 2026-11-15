import type { CorrectOption, PaperAnswerKey, Subject } from "@/lib/types"

// { [paperId]: { [questionNumber]: pickedOption } }
export type Progress = Record<string, Record<string, number>>

export interface Score {
  attempted: number
  correct: number
  accuracy: number | null
}

export interface PaperScore extends Score {
  total: number
  subjects: { subject: Subject; total: number; score: Score }[]
}

const STORAGE_KEY = "mugglemedico:progress:v1"
const CHANGE_EVENT = "mugglemedico:progress"
const EMPTY: Progress = {}

let cachedRaw: string | null = null
let cachedValue: Progress = EMPTY

function readRaw(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function parse(raw: string | null): Progress {
  if (!raw) return EMPTY
  try {
    const value = JSON.parse(raw)
    return value && typeof value === "object" ? (value as Progress) : EMPTY
  } catch {
    return EMPTY
  }
}

export function getProgress(): Progress {
  const raw = readRaw()
  if (raw !== cachedRaw) {
    cachedRaw = raw
    cachedValue = parse(raw)
  }
  return cachedValue
}

export function getServerProgress(): Progress {
  return EMPTY
}

function save(next: Progress) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // storage full or blocked: keep working without saving
  }
  try {
    window.dispatchEvent(new Event(CHANGE_EVENT))
  } catch {
    // ignore
  }
}

export function subscribeProgress(onChange: () => void) {
  window.addEventListener(CHANGE_EVENT, onChange)
  window.addEventListener("storage", onChange)
  return () => {
    window.removeEventListener(CHANGE_EVENT, onChange)
    window.removeEventListener("storage", onChange)
  }
}

// The first pick for a question is final.
export function savePick(paperId: string, number: number, option: number) {
  const current = getProgress()
  const paper = current[paperId] ?? {}
  if (paper[number] !== undefined) return
  save({ ...current, [paperId]: { ...paper, [number]: option } })
}

export function resetPaper(paperId: string) {
  const next = { ...getProgress() }
  delete next[paperId]
  save(next)
}

export function resetAll() {
  save({})
}

export function isCorrect(correct: CorrectOption, picked: number) {
  if (correct === null) return false
  return Array.isArray(correct) ? correct.includes(picked) : correct === picked
}

function emptyScore(): Score {
  return { attempted: 0, correct: 0, accuracy: null }
}

function finish(score: Score): Score {
  return {
    ...score,
    accuracy:
      score.attempted > 0
        ? Math.round((score.correct / score.attempted) * 100)
        : null,
  }
}

export function scorePaper(
  paper: PaperAnswerKey,
  picks: Record<string, number> | undefined
): PaperScore {
  const overall = emptyScore()
  const bySubject = new Map<Subject, { total: number; score: Score }>()

  for (const question of paper.questions) {
    let entry = bySubject.get(question.subject)
    if (!entry) {
      entry = { total: 0, score: emptyScore() }
      bySubject.set(question.subject, entry)
    }
    entry.total += 1

    const picked = picks?.[question.number]
    if (picked === undefined || question.correct === null) continue
    overall.attempted += 1
    entry.score.attempted += 1
    if (isCorrect(question.correct, picked)) {
      overall.correct += 1
      entry.score.correct += 1
    }
  }

  return {
    ...finish(overall),
    total: paper.questions.length,
    subjects: [...bySubject.entries()].map(([subject, entry]) => ({
      subject,
      total: entry.total,
      score: finish(entry.score),
    })),
  }
}
