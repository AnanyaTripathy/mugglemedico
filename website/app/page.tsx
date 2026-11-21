import { AppPromo } from "@/components/custom/app-promo"
import { Archive } from "@/components/custom/archive"
import { Hero } from "@/components/custom/hero"
import { getAvailablePapers, getSampleQuestion, getStats } from "@/lib/papers"

export default function HomePage() {
  const papers = getAvailablePapers()
  const stats = getStats(papers)
  const sample = getSampleQuestion("2023", 165)

  return (
    <>
      <Hero years={stats.years} questions={stats.questions} sample={sample} />
      <Archive papers={papers} />
      <AppPromo />
    </>
  )
}
