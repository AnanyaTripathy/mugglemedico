import type { Metadata } from "next"

import { Archive } from "@/components/custom/archive"
import { getAvailablePapers } from "@/lib/papers"

export const metadata: Metadata = {
  title: "All Previous Year Papers — MuggleMedico",
}

export default function PapersPage() {
  return <Archive papers={getAvailablePapers()} />
}
