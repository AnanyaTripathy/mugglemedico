"use client"

import * as React from "react"
import Link from "next/link"
import { Dialog as DialogPrimitive } from "radix-ui"

import {
  Dialog,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogTitle,
} from "@/components/ui/dialog"
import type { PaperIndexEntry } from "@/lib/types"

import { filterPapers, recentPapers } from "./search"

function SearchIcon({ size }: { size: number }) {
  return (
    <svg
      width={size}
      height={size}
      fill="none"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="2"
      aria-hidden
    >
      <circle cx="11" cy="11" r="8" />
      <path d="m21 21-4.35-4.35" />
    </svg>
  )
}

export function SearchDialog({ papers }: { papers: PaperIndexEntry[] }) {
  const [open, setOpen] = React.useState(false)
  const [query, setQuery] = React.useState("")

  React.useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null
      const typing =
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA" ||
        target?.isContentEditable
      if (event.key === "/" && !event.ctrlKey && !event.metaKey && !typing) {
        event.preventDefault()
        setOpen(true)
      }
    }
    document.addEventListener("keydown", onKeyDown)
    return () => document.removeEventListener("keydown", onKeyDown)
  }, [])

  function onOpenChange(next: boolean) {
    setOpen(next)
    if (!next) setQuery("")
  }

  const trimmed = query.trim()
  const results = trimmed ? filterPapers(papers, trimmed) : recentPapers(papers)

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Trigger asChild>
        <div
          role="button"
          tabIndex={0}
          aria-label="Open search"
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault()
              setOpen(true)
            }
          }}
          className="flex cursor-pointer items-center gap-2 rounded-[8px] border border-border bg-surface-1 px-3 py-[6px] text-[13px] text-ink-3 transition-[border-color,background] hover:border-blue hover:bg-surface max-[480px]:size-9 max-[480px]:justify-center max-[480px]:p-0"
        >
          <span className="opacity-50">
            <SearchIcon size={15} />
          </span>
          <span className="max-[480px]:hidden">Search papers</span>
          <kbd className="rounded-[4px] border border-border bg-surface-2 px-[5px] py-px font-mono text-[10px] text-ink-4 max-[480px]:hidden">
            /
          </kbd>
        </div>
      </DialogPrimitive.Trigger>
      <DialogPortal>
        <DialogOverlay className="z-[999] bg-[rgba(15,23,42,0.6)] backdrop-blur-[4px] duration-0 supports-backdrop-filter:backdrop-blur-[4px] data-open:animate-none data-closed:animate-none" />
        <DialogPrimitive.Content
          aria-label="Search papers"
          onClick={(event) => {
            if (event.target === event.currentTarget) onOpenChange(false)
          }}
          className="fixed inset-0 z-[999] flex items-start justify-center pt-20 outline-none max-[600px]:px-3 max-[600px]:pt-10"
        >
          <DialogTitle className="sr-only">Search papers</DialogTitle>
          <DialogDescription className="sr-only">
            Search the available papers by year or paper set.
          </DialogDescription>
          <div className="w-full max-w-[560px] overflow-hidden rounded-card border border-border bg-surface shadow-lg">
            <div className="flex items-center gap-3 border-b border-border px-4 py-[14px]">
              <span className="shrink-0 text-ink-3">
                <SearchIcon size={18} />
              </span>
              <input
                type="text"
                autoFocus
                autoComplete="off"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search by year, paper set, or question number…"
                className="flex-1 border-none bg-transparent text-[15px] leading-[normal] text-ink outline-none placeholder:text-ink-4"
              />
              <span
                onClick={() => onOpenChange(false)}
                className="cursor-pointer rounded-[4px] border border-border bg-surface-2 px-[6px] py-[2px] text-[11px] text-ink-4"
              >
                Esc
              </span>
            </div>
            <div className="max-h-[400px] overflow-y-auto p-2">
              {results.length === 0 ? (
                <div className="px-4 py-5 text-center text-[14px] text-ink-3">
                  No papers found
                </div>
              ) : (
                <>
                  <div className="px-[10px] pt-2 pb-1 text-[11px] font-semibold tracking-[0.5px] text-ink-4 uppercase">
                    {trimmed ? "Results" : "Recent"}
                  </div>
                  {results.map((paper) => (
                    <Link
                      key={paper.id}
                      href={`/papers/${paper.id}/`}
                      onClick={() => onOpenChange(false)}
                      className="flex cursor-pointer items-center gap-3 rounded-[8px] px-3 py-[10px] text-ink no-underline transition-colors hover:bg-surface-1"
                    >
                      <div className="flex size-8 shrink-0 items-center justify-center rounded-[8px] bg-blue-light text-[14px] font-bold text-blue">
                        {String(paper.year).slice(-2)}
                      </div>
                      <div>
                        <div className="text-[14px] font-medium">
                          {paper.title}
                        </div>
                        <div className="text-[12px] text-ink-3">
                          {paper.questionCount} questions · Official paper
                        </div>
                      </div>
                    </Link>
                  ))}
                </>
              )}
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  )
}
