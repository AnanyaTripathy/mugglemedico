"use client"

import * as React from "react"

import {
  getProgress,
  getServerProgress,
  subscribeProgress,
} from "@/lib/progress"

const NO_PICKS: Record<string, number> = {}

// answers saved in this browser for one paper
export function usePaperPicks(paperId: string) {
  const progress = React.useSyncExternalStore(
    subscribeProgress,
    getProgress,
    getServerProgress
  )
  return progress[paperId] ?? NO_PICKS
}
