import Link from "next/link"
import { Dna } from "lucide-react"

import { SearchDialog } from "@/components/custom/search-dialog"
import { ThemeToggle } from "@/components/custom/theme-toggle"
import type { PaperIndexEntry } from "@/lib/types"

export function Nav({ papers }: { papers: PaperIndexEntry[] }) {
  return (
    <nav className="sticky top-0 z-[100] border-b border-border bg-surface backdrop-blur-[12px]">
      <div className="mx-auto flex h-[60px] max-w-[1120px] items-center justify-between px-6 max-[600px]:px-4">
        <Link
          href="/"
          className="flex items-center gap-[10px] text-[18px] font-bold tracking-[-0.3px] text-ink no-underline"
        >
          <span className="flex size-8 items-center justify-center rounded-[8px] bg-blue text-white">
            <Dna className="size-[18px]" strokeWidth={2.25} aria-hidden />
          </span>
          Muggle<span className="text-blue">Medico</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link
            href="/progress/"
            className="mr-2 text-[13px] text-ink-3 no-underline transition-colors hover:text-blue max-[600px]:mr-1"
          >
            Progress
          </Link>
          <SearchDialog papers={papers} />
          <ThemeToggle />
        </div>
      </div>
    </nav>
  )
}
