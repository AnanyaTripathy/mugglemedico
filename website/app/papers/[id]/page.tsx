import type { Metadata } from "next"
import { notFound } from "next/navigation"

import "katex/dist/katex.min.css"

import { Practice } from "@/components/custom/practice"
import { getAvailablePapers, getPaper } from "@/lib/papers"

export const dynamicParams = false

export function generateStaticParams() {
  return getAvailablePapers().map((paper) => ({ id: paper.id }))
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>
}): Promise<Metadata> {
  const { id } = await params
  const paper = getPaper(id)
  return { title: paper ? `${paper.title} — MuggleMedico` : "MuggleMedico" }
}

export default async function PaperPage({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  const paper = getPaper(id)
  if (!paper) notFound()

  return <Practice paper={paper} />
}
