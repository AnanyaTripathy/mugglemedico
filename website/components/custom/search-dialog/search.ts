import type { PaperIndexEntry } from "@/lib/types"

const MAX_RESULTS = 8
const RECENT_COUNT = 3

export function filterPapers(papers: PaperIndexEntry[], query: string) {
  const q = query.toLowerCase().trim()
  return papers
    .filter((paper) => paper.title.toLowerCase().includes(q))
    .slice(0, MAX_RESULTS)
}

// newest papers that exist, so the list never points at a missing paper
export function recentPapers(papers: PaperIndexEntry[]) {
  return [...papers].sort((a, b) => b.year - a.year).slice(0, RECENT_COUNT)
}
