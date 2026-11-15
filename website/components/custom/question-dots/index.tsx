"use client"

import * as React from "react"
import { LayoutGrid } from "lucide-react"

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

export interface DotItem {
  number: number
  answered: boolean
}

interface QuestionDotsProps {
  items: DotItem[]
  current: number
  onSelect: (number: number) => void
}

export function QuestionDots({ items, current, onSelect }: QuestionDotsProps) {
  const [open, setOpen] = React.useState(false)
  const answeredCount = items.filter((item) => item.answered).length

  return (
    <>
      {/* desktop: the row of dots */}
      <div
        aria-label="Question progress"
        className="mb-5 flex flex-wrap gap-[3px] max-[600px]:hidden"
      >
        {items.map((item) => (
          <button
            key={item.number}
            type="button"
            title={`Q${item.number}`}
            aria-label={`Question ${item.number}`}
            onClick={() => onSelect(item.number)}
            className={cn(
              "size-[6px] cursor-pointer rounded-full bg-border-2 transition-colors",
              item.number === current && "bg-blue",
              item.answered && "bg-ok"
            )}
          />
        ))}
      </div>

      {/* phone: the same list as a grid in a bottom sheet */}
      <div className="mb-5 hidden max-[600px]:block">
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <button
              type="button"
              className="flex cursor-pointer items-center gap-2 rounded-[7px] border border-border bg-surface-1 px-3 py-[6px] font-control text-[12px] leading-[normal] font-medium text-ink-2 transition-all hover:border-blue hover:text-blue"
            >
              <LayoutGrid className="size-[14px]" aria-hidden />
              All questions
              <span className="text-ink-4">
                {answeredCount}/{items.length} answered
              </span>
            </button>
          </SheetTrigger>
          <SheetContent
            side="bottom"
            className="max-h-[75vh] gap-0 rounded-t-card border-border bg-surface text-ink"
          >
            <SheetHeader className="px-4 pt-4 pb-3">
              <SheetTitle className="text-[15px] font-bold text-ink">
                Questions
              </SheetTitle>
              <SheetDescription className="text-[12px] text-ink-3">
                {answeredCount} of {items.length} answered
              </SheetDescription>
            </SheetHeader>
            <div className="grid grid-cols-6 gap-2 overflow-y-auto px-4 pb-6">
              {items.map((item) => (
                <button
                  key={item.number}
                  type="button"
                  aria-label={`Question ${item.number}`}
                  aria-current={item.number === current ? "true" : undefined}
                  onClick={() => {
                    onSelect(item.number)
                    setOpen(false)
                  }}
                  className={cn(
                    "flex h-10 cursor-pointer items-center justify-center rounded-[8px] border border-border bg-surface text-[13px] font-semibold text-ink-2 transition-all",
                    item.answered && "border-ok bg-ok-soft text-ok-ink",
                    item.number === current && "border-blue ring-2 ring-blue/30"
                  )}
                >
                  {item.number}
                </button>
              ))}
            </div>
          </SheetContent>
        </Sheet>
      </div>
    </>
  )
}
