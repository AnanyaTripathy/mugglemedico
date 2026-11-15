import { AppPromo } from "@/components/custom/app-promo"
import { Archive } from "@/components/custom/archive"
import { Hero } from "@/components/custom/hero"
import { getAvailablePapers, getStats } from "@/lib/papers"

export default function HomePage() {
  const papers = getAvailablePapers()
  const stats = getStats(papers)

  return (
    <>
      <Hero years={stats.years} questions={stats.questions} />
      <Archive papers={papers} />
      <AppPromo />
    </>
  )
}
