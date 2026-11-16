import fs from "node:fs"
import path from "node:path"

import { getQuestionContent } from "@/lib/question-text"
import type {
  Paper,
  PaperAnswerKey,
  PaperFile,
  PaperIndexEntry,
  Question,
} from "@/lib/types"

// Read at build time only; the site is a static export.
const DATA_DIR = path.join(process.cwd(), "data", "papers")

function readJson<T>(file: string): T {
  return JSON.parse(fs.readFileSync(path.join(DATA_DIR, file), "utf8")) as T
}

// Only papers that actually exist are returned, so no page can link to a
// paper that has not been added yet.
export function getAvailablePapers(): PaperIndexEntry[] {
  return readJson<PaperIndexEntry[]>("index.json")
    .filter((paper) => paper.available)
    .sort((a, b) => b.year - a.year || a.id.localeCompare(b.id))
}

export function getPaper(id: string): Paper | null {
  const entry = getAvailablePapers().find((paper) => paper.id === id)
  if (!entry) return null

  const file = readJson<PaperFile>(`${id}.json`)
  // a question that is known to be missing keeps its place in the paper and
  // shows the reason, so the numbering never skips without explanation
  const placeholders: Question[] = (file.missing ?? []).map((gap) => ({
    id: `${file.id}-q${gap.number}`,
    year: file.year,
    exam: file.exam,
    subject: gap.subject,
    number: gap.number,
    image: "",
    width: 0,
    height: 0,
    correct: null,
    unavailable: gap.reason,
  }))

  return {
    id: file.id,
    year: file.year,
    exam: file.exam,
    title: file.title,
    optionLabels: file.optionLabels ?? ["1", "2", "3", "4"],
    questions: [
      ...file.questions.map((question) => ({
        ...question,
        content:
          question.correct === null
            ? null
            : getQuestionContent(file.id, question.number),
      })),
      ...placeholders,
    ].sort((a, b) => a.number - b.number),
  }
}

export function getAnswerKeys(): PaperAnswerKey[] {
  return getAvailablePapers().flatMap((entry) => {
    const paper = getPaper(entry.id)
    if (!paper) return []
    return {
      id: paper.id,
      title: paper.title,
      questions: paper.questions
        .filter(
          (question) => !question.unavailable && question.correct !== null
        )
        .map(({ number, subject, correct }) => ({ number, subject, correct })),
    }
  })
}

export function getStats(papers: PaperIndexEntry[]) {
  const years = new Set(papers.map((paper) => paper.year)).size
  const questions = papers.reduce((sum, paper) => sum + paper.questionCount, 0)
  return { years, questions }
}
