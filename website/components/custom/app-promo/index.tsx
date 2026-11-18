import { Brain, Dna, Microscope, ShieldPlus, Sprout } from "lucide-react"

import { PhoneMockup } from "./phone-mockup"

const features = [
  {
    icon: ShieldPlus,
    text: "Visualise how pathogens interact with the immune system in real time",
  },
  {
    icon: Microscope,
    text: "Play through biotechnology processes like gene cloning and PCR",
  },
  {
    icon: Sprout,
    text: "Explore plant physiology, food production, and ecosystem dynamics",
  },
  {
    icon: Brain,
    text: "Understand human physiology through interactive body simulations",
  },
]

export function AppPromo() {
  return (
    <div id="app" className="mx-auto max-w-[1120px] px-6 pb-20">
      <div className="relative mx-auto mb-[60px] grid max-w-[1072px] grid-cols-[1fr_280px] items-center gap-[60px] overflow-hidden rounded-panel bg-[linear-gradient(135deg,#0f172a_0%,#1e3a5f_100%)] p-[60px] before:pointer-events-none before:absolute before:-top-[60px] before:right-[100px] before:size-[300px] before:bg-[radial-gradient(circle,rgba(26,110,245,0.2)_0%,transparent_70%)] before:content-[''] max-[900px]:grid-cols-1 max-[900px]:gap-10 max-[900px]:px-8 max-[900px]:py-10 max-[600px]:mx-4 max-[600px]:mb-12 max-[600px]:px-6 max-[600px]:py-8">
        <div>
          <div className="mb-4 inline-flex items-center gap-[6px] rounded-full border border-[rgba(96,165,250,0.2)] bg-[rgba(26,110,245,0.15)] px-3 py-[5px] text-[12px] font-semibold text-[#60a5fa]">
            <Dna className="size-[13px]" aria-hidden />
            MuggleMedico App
          </div>
          <h2 className="mb-[14px] text-[30px] font-bold tracking-[-0.5px] text-white">
            Learn Biology Through
            <br />
            <em className="text-[#60a5fa] not-italic">Interactive Games</em>
          </h2>
          <p className="mb-6 text-[15px] leading-[1.75] text-[#94a3b8]">
            The MuggleMedico app is not a PYQ practice app. It&apos;s a
            collection of immersive educational games that teach Biology
            concepts through gameplay — so students can actually understand
            what&apos;s happening, not just memorise answers.
          </p>
          <div className="mb-7 flex flex-col gap-3">
            {features.map(({ icon: Icon, text }) => (
              <div
                key={text}
                className="flex items-start gap-3 text-[14px] text-[#cbd5e1]"
              >
                <div className="flex size-7 shrink-0 items-center justify-center rounded-[7px] bg-[rgba(26,110,245,0.15)] text-[#60a5fa]">
                  <Icon className="size-[15px]" aria-hidden />
                </div>
                <div>{text}</div>
              </div>
            ))}
          </div>
          <a
            href="https://play.google.com/store/apps/details?id=com.BeingAnanya.Mugglemedico"
            target="_blank"
            rel="noopener"
            className="inline-flex cursor-pointer items-center gap-[10px] rounded-lg bg-[#1a6ef5] px-6 py-[13px] text-[14px] font-semibold text-white no-underline transition-all hover:-translate-y-px hover:bg-[#1250b5]"
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="currentColor"
              aria-hidden
            >
              <path d="M3.18 23.76c.35.19.74.24 1.12.17l11.9-11.9L3.28.13C2.92.06 2.53.12 2.18.3A2 2 0 0 0 1 2.12v19.76c0 .77.42 1.48 1.08 1.88h.1zm2.13-2.94L16.5 12 5.31 3.18v17.64zm12.56-9.31L15.5 9.2l2.37 2.37 2.42-1.39A1.2 1.2 0 0 0 21 9.12a1.2 1.2 0 0 0-.71-1.06l-2.42-1.55z" />
            </svg>
            Download on Google Play
          </a>
          <p className="mt-[10px] text-[12px] text-[#64748b]">
            Learn Biology by playing games that explain concepts visually — not
            through quizzes or PYQ practice.
          </p>
        </div>
        <PhoneMockup />
      </div>
    </div>
  )
}
