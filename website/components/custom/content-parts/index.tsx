/* eslint-disable @next/next/no-img-element */
import { cn } from "@/lib/utils"
import { PRINT_TO_SITE, type ContentPart } from "@/lib/types"

// Text parts are HTML made at build time (escaped text, KaTeX formulas).
// Image parts are small crops of one line, with a transparent background, so
// they sit in the text at the text's height and can be inverted in dark mode.
export function ContentParts({
  parts,
  className,
}: {
  parts: ContentPart[]
  className?: string
}) {
  return (
    <span className={className}>
      {parts.map((part, index) => (
        <span key={index}>
          {index > 0 && " "}
          {part.t === "text" ? (
            <span dangerouslySetInnerHTML={{ __html: part.html }} />
          ) : (
            <img
              src={part.src}
              alt="formula"
              width={part.width}
              height={part.height}
              style={{
                height: `${part.em * PRINT_TO_SITE}em`,
                width: "auto",
                verticalAlign: `-${part.drop * PRINT_TO_SITE}em`,
              }}
              className={cn("inline max-w-full dark:invert")}
            />
          )}
        </span>
      ))}
    </span>
  )
}
