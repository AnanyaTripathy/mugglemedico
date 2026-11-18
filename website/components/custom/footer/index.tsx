import Link from "next/link"

import { CurrentYear } from "./current-year"

const linkClass =
  "text-[13px] text-ink-3 no-underline transition-colors hover:text-blue"

export function Footer() {
  return (
    <footer className="border-t border-border px-6 py-8">
      <div className="mx-auto flex max-w-280 flex-wrap items-center justify-between gap-4 max-[600px]:flex-col max-[600px]:gap-3">
        <div className="text-[15px] font-bold text-ink">
          Muggle<span className="text-blue">Medico</span>
        </div>
        <div className="flex flex-wrap items-center gap-6 max-[600px]:justify-center">
          <div className="flex gap-6">
            <Link href="/progress" className={linkClass}>
              Progress
            </Link>
            <Link href="/privacy-policy" className={linkClass}>
              Privacy Policy
            </Link>

            <Link href="/terms-and-conditions" className={linkClass}>
              Terms & Conditions
            </Link>
          </div>
          <div className="text-[12px] text-ink-4">
            © <CurrentYear /> MuggleMedico. All rights reserved.
          </div>
        </div>
      </div>
    </footer>
  )
}
