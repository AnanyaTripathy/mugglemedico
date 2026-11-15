import Link from "next/link"

export default function NotFound() {
  return (
    <section className="mx-auto max-w-[1120px] px-6 py-[60px] max-[600px]:px-4 max-[600px]:py-10">
      <div className="mb-[10px] text-[12px] font-semibold tracking-[0.5px] text-blue uppercase">
        Not found
      </div>
      <h2 className="mb-[10px] text-[28px] font-bold tracking-[-0.5px] text-ink max-[600px]:text-[22px]">
        This page does not exist
      </h2>
      <p className="mb-8 max-w-[520px] text-[15px] text-ink-3">
        The paper or page you are looking for is not available.
      </p>
      <Link
        href="/"
        className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-blue px-6 py-3 text-[14px] font-semibold text-white no-underline shadow-[0_2px_8px_rgba(26,110,245,0.3)] transition-all hover:-translate-y-px hover:bg-blue-dark hover:shadow-[0_4px_16px_rgba(26,110,245,0.35)] active:translate-y-0"
      >
        Back to all papers
      </Link>
    </section>
  )
}
