import { sampleIndex, samplePaper } from "@/data/sample"
import type { Paper, PaperAnswerKey, PaperIndexEntry } from "@/lib/types"

// Only papers that actually exist are returned, so no page can link to a
// paper that has not been added yet.
export function getAvailablePapers(): PaperIndexEntry[] {
  return sampleIndex.filter((paper) => paper.available)
}

export function getPaper(id: string): Paper | null {
  const entry = getAvailablePapers().find((paper) => paper.id === id)
  return entry ? samplePaper(entry) : null
}

export function getAnswerKeys(): PaperAnswerKey[] {
  return getAvailablePapers().flatMap((entry) => {
    const paper = getPaper(entry.id)
    if (!paper) return []
    return {
      id: paper.id,
      title: paper.title,
      questions: paper.questions.map(({ number, subject, correct }) => ({
        number,
        subject,
        correct,
      })),
    }
  })
}

export function getStats(papers: PaperIndexEntry[]) {
  const years = new Set(papers.map((paper) => paper.year)).size
  const questions = papers.reduce((sum, paper) => sum + paper.questionCount, 0)
  return { years, questions }
}
