import { HeroCard } from "@/components/custom/hero-card"
import type { SampleQuestion } from "@/lib/papers"

interface HeroProps {
  years: number
  questions: number
  sample: SampleQuestion
}

// "5400+" style: rounded down to the nearest hundred
function formatQuestions(total: number) {
  return total >= 100 ? `${Math.floor(total / 100) * 100}+` : String(total)
}

export function Hero({ years, questions, sample }: HeroProps) {
  const stats = [
    { value: String(years), label: "Years of papers" },
    { value: formatQuestions(questions), label: "Questions" },
    { value: "100%", label: "Official & free" },
  ]

  return (
    <div className="mx-auto grid max-w-[1120px] grid-cols-[1fr_420px] items-center gap-[60px] px-6 pt-20 pb-[60px] max-[900px]:grid-cols-1 max-[900px]:gap-10 max-[900px]:py-10 max-[600px]:px-4 max-[600px]:py-7">
      <div className="animate-fade-up motion-reduce:animate-none">
        <div className="mb-5 inline-flex items-center gap-[6px] rounded-full bg-blue-light py-[5px] pr-3 pl-2 text-[12px] font-semibold tracking-[0.2px] text-blue">
          <span className="inline-block size-[6px] rounded-full bg-blue" />
          Free · No signup required
        </div>
        <h1 className="mb-[18px] text-[clamp(30px,4vw,48px)] leading-[1.15] font-bold tracking-[-1px] text-ink max-[600px]:text-[26px]">
          Official NEET &amp; AIPMT Papers
          <br />
          <em className="text-blue not-italic">(2000–2026)</em>
        </h1>
        <p className="mb-8 max-w-[480px] text-[16px] leading-[1.7] text-ink-2">
          Practice authentic NEET and AIPMT previous year papers exactly as
          published by the examination authorities. Zero distractions.
        </p>
        <div className="flex flex-wrap gap-3 max-[600px]:flex-col">
          <a
            href="#archive"
            className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-blue px-6 py-3 text-[14px] font-semibold text-white no-underline shadow-[0_2px_8px_rgba(26,110,245,0.3)] transition-all hover:-translate-y-px hover:bg-blue-dark hover:shadow-[0_4px_16px_rgba(26,110,245,0.35)] active:translate-y-0"
          >
            <svg
              width="16"
              height="16"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden
            >
              <polygon points="5,3 19,12 5,21" />
            </svg>
            Start Solving
          </a>
          <a
            href="#app"
            className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-border-2 bg-surface px-6 py-3 text-[14px] font-medium text-ink no-underline transition-all hover:border-blue hover:bg-blue-light hover:text-blue"
          >
            <svg
              width="16"
              height="16"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden
            >
              <rect x="5" y="2" width="14" height="20" rx="2" />
              <line x1="12" y1="18" x2="12.01" y2="18" />
            </svg>
            Download App
          </a>
        </div>
        <div className="mt-10 flex gap-8">
          {stats.map((stat) => (
            <div key={stat.label}>
              <div className="text-[24px] font-bold tracking-[-0.5px] text-ink">
                {stat.value}
              </div>
              <div className="mt-[2px] text-[12px] text-ink-3">
                {stat.label}
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="relative flex animate-fade-up items-center justify-center [animation-delay:0.1s] motion-reduce:animate-none max-[900px]:justify-start">
        <HeroCard sample={sample} />
      </div>
    </div>
  )
}
