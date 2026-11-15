import Link from "next/link"

import { CurrentYear } from "./current-year"

const linkClass =
  "text-[13px] text-ink-3 no-underline transition-colors hover:text-blue"

export function Footer() {
  return (
    <footer className="border-t border-border px-6 py-8">
      <div className="mx-auto flex max-w-[1120px] flex-wrap items-center justify-between gap-4 max-[600px]:flex-col max-[600px]:gap-3">
        <div className="text-[15px] font-bold text-ink">
          Muggle<span className="text-blue">Medico</span>
        </div>
        <div className="flex gap-6">
          <a href="#" className={linkClass}>
            About
          </a>
          <Link href="/progress/" className={linkClass}>
            Progress
          </Link>
          <a
            href="https://mugglemedico.com/privacy-policy/"
            className={linkClass}
          >
            Privacy Policy
          </a>
        </div>
        <div className="text-[12px] text-ink-4">
          © <CurrentYear /> MuggleMedico. All rights reserved.
        </div>
      </div>
    </footer>
  )
}
