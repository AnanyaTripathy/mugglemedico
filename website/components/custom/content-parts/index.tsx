/* eslint-disable @next/next/no-img-element */
import { cn } from "@/lib/utils"
import { PRINT_TO_SITE, type ContentPart } from "@/lib/types"

type TablePart = Extract<ContentPart, { t: "table" }>

// Tables from the paper (match the column, answer codes). Cell HTML is made
// at build time like the rest of the text.
function TableBlock({ part }: { part: TablePart }) {
  return (
    <span
      className={cn(
        "my-3 block overflow-x-auto",
        // answer codes line up with the option text, after the option label
        part.grid && part.header && "my-2 pl-[56px]"
      )}
    >
      <table
        className={cn(
          "border-collapse text-[14px] leading-[1.5]",
          part.grid && "table-fixed"
        )}
      >
        <tbody>
          {part.rows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, cellIndex) => {
                const Cell = part.header && rowIndex === 0 ? "th" : "td"
                return (
                  <Cell
                    key={cellIndex}
                    className={cn(
                      part.grid
                        ? "w-[3em] px-1 text-center"
                        : "border border-border px-3 py-[6px] text-left align-top",
                      Cell === "th" && "font-semibold text-ink"
                    )}
                    dangerouslySetInnerHTML={{ __html: cell }}
                  />
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </span>
  )
}

// Text parts are HTML made at build time (escaped text, KaTeX formulas).
// Image parts are small crops of one line, with a transparent background, so
// they sit in the text at the text's height and can be inverted in dark mode.
// Pictures keep their white paper and are never inverted.
export function ContentParts({
  parts,
  className,
}: {
  parts: ContentPart[]
  className?: string
}) {
  return (
    <span className={className}>
      {parts.map((part, index) => {
        if (part.t === "table") return <TableBlock key={index} part={part} />
        if (part.t === "text") {
          return (
            <span key={index}>
              {index > 0 && " "}
              <span dangerouslySetInnerHTML={{ __html: part.html }} />
            </span>
          )
        }
        const image = (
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
            className={cn(
              "inline max-w-full",
              part.invert ? "dark:invert" : "rounded-[4px] bg-white"
            )}
          />
        )
        return part.block ? (
          <span key={index} className="my-2 block">
            {image}
          </span>
        ) : (
          <span key={index}>
            {index > 0 && " "}
            {image}
          </span>
        )
      })}
    </span>
  )
}
