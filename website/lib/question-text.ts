import fs from "node:fs"
import path from "node:path"

import katex from "katex"

import type {
  ContentPart,
  QuestionContent,
  StoredContent,
  StoredPart,
} from "@/lib/types"

// Read at build time only. Text comes from scripts/extract_text.py.
const TEXT_DIR = path.join(process.cwd(), "data", "text")

// TEXT_PREVIEW=1 shows questions that are not reviewed yet, for checking a
// local build. A normal build only shows reviewed questions as text.
const SHOW_UNREVIEWED = process.env.TEXT_PREVIEW === "1"

function escapeHtml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
}

/**
 * Turn stored text into HTML: $...$ is LaTeX (rendered with KaTeX now, so
 * the page needs no script for it), *...* is italic, \$ and \* are literal.
 * Returns null when any formula cannot be rendered.
 */
export function renderText(value: string): string | null {
  let html = ""
  let plain = ""
  let italic = false
  const flush = () => {
    html += escapeHtml(plain)
    plain = ""
  }
  for (let i = 0; i < value.length; i++) {
    const char = value[i]
    if (char === "\\" && (value[i + 1] === "$" || value[i + 1] === "*")) {
      plain += value[i + 1]
      i++
      continue
    }
    if (char === "*") {
      flush()
      html += italic ? "</em>" : "<em>"
      italic = !italic
      continue
    }
    if (char === "$") {
      const end = value.indexOf("$", i + 1)
      if (end < 0) return null
      flush()
      try {
        html += katex.renderToString(value.slice(i + 1, end), {
          throwOnError: true,
          output: "html",
        })
      } catch {
        return null
      }
      i = end
      continue
    }
    plain += char
  }
  flush()
  if (italic) html += "</em>"
  return html
}

function toPart(part: StoredPart): ContentPart | null {
  if (part.t === "img") {
    return {
      t: "img",
      src: part.src,
      width: part.w,
      height: part.h,
      em: part.em,
      drop: part.drop,
      invert: part.invert !== false,
      block: part.block === true,
    }
  }
  if (part.t === "table") {
    const rows = part.rows.map((row) => row.map(renderText))
    if (rows.some((row) => row.includes(null))) return null
    return {
      t: "table",
      rows: rows as string[][],
      header: part.header === true,
      grid: part.grid === true,
    }
  }
  const html = renderText(part.v)
  return html === null ? null : { t: "text", html }
}

function readPaperText(id: string): Record<string, StoredContent> {
  const file = path.join(TEXT_DIR, `${id}.json`)
  if (!fs.existsSync(file)) return {}
  return JSON.parse(fs.readFileSync(file, "utf8")).questions ?? {}
}

const cache = new Map<string, Record<string, StoredContent>>()

/** The text version of a question, or null when it should stay an image. */
export function getQuestionContent(
  paperId: string,
  number: number
): QuestionContent | null {
  if (!cache.has(paperId)) cache.set(paperId, readPaperText(paperId))
  const stored = cache.get(paperId)?.[String(number)]
  if (!stored || stored.status === "image" || !stored.options) return null
  if (!stored.reviewed && !SHOW_UNREVIEWED) return null

  const stem = stored.stem.map(toPart)
  const options = stored.options.map((option) => option.map(toPart))
  if (stem.includes(null) || options.some((option) => option.includes(null))) {
    return null
  }
  return {
    size: stored.size,
    stem: stem as ContentPart[],
    figure: stored.figure
      ? {
          src: stored.figure.src,
          width: stored.figure.w,
          height: stored.figure.h,
        }
      : null,
    options: options as ContentPart[][],
  }
}
