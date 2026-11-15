// Runs before every build. Fails the build if a paper that is marked as
// available has gaps, bad answers or missing images, so nothing goes live
// with silent holes. Known gaps are allowed but printed every time.

import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..")
const dataDir = path.join(root, "data", "papers")
const publicDir = path.join(root, "public")
const SUBJECTS = ["physics", "chemistry", "biology", "botany", "zoology"]

const errors = []
const warnings = []

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8"))
}

function validAnswer(correct) {
  const options = Array.isArray(correct) ? correct : [correct]
  return options.length > 0 && options.every((o) => [1, 2, 3, 4].includes(o))
}

function checkPaper(entry) {
  const fail = (message) => errors.push(`${entry.id}: ${message}`)
  const file = path.join(dataDir, `${entry.id}.json`)
  if (!fs.existsSync(file)) return fail("paper file is missing")

  const paper = readJson(file)
  const questions = paper.questions ?? []
  const missing = paper.missing ?? []

  if (questions.length === 0) return fail("has no questions")
  if (questions.length !== entry.questionCount) {
    fail(
      `index says ${entry.questionCount} questions, file has ${questions.length}`
    )
  }

  const numbers = [...questions, ...missing].map((q) => q.number)
  const seen = new Set()
  for (const number of numbers) {
    if (seen.has(number)) fail(`Q${number} appears twice`)
    seen.add(number)
  }
  const last = Math.max(...numbers)
  for (let number = 1; number <= last; number++) {
    if (!seen.has(number)) fail(`Q${number} is missing with no recorded reason`)
  }

  for (const gap of missing) {
    if (!gap.reason) fail(`Q${gap.number} is marked missing without a reason`)
    if (!SUBJECTS.includes(gap.subject)) fail(`Q${gap.number} has no subject`)
    warnings.push(`${entry.id}: Q${gap.number} not available (${gap.reason})`)
  }

  for (const q of questions) {
    if (!SUBJECTS.includes(q.subject)) fail(`Q${q.number} has no subject`)
    if (q.correct === null) {
      if (!q.note) fail(`Q${q.number} has no answer and no reason`)
      else
        warnings.push(
          `${entry.id}: Q${q.number} has no valid answer (${q.note})`
        )
    } else if (!validAnswer(q.correct)) {
      fail(`Q${q.number} has no usable answer`)
    }
    if (!(q.width > 0 && q.height > 0)) fail(`Q${q.number} has no image size`)
    if (!q.image || !fs.existsSync(path.join(publicDir, q.image))) {
      fail(`Q${q.number} image not found: ${q.image}`)
    }
  }
}

const indexFile = path.join(dataDir, "index.json")
if (!fs.existsSync(indexFile)) {
  errors.push("data/papers/index.json is missing")
} else {
  const index = readJson(indexFile)
  const available = index.filter((entry) => entry.available)
  if (available.length === 0) errors.push("no paper is marked as available")
  for (const entry of index) {
    if (entry.available) checkPaper(entry)
    else warnings.push(`${entry.id}: not available, hidden from the site`)
  }
  console.log(`Checked ${available.length} available paper(s).`)
}

for (const warning of warnings) console.warn(`WARNING  ${warning}`)
for (const error of errors) console.error(`ERROR    ${error}`)

if (errors.length > 0) {
  console.error(
    `\nData check failed with ${errors.length} error(s). Build stopped.`
  )
  process.exit(1)
}
console.log("Data check passed.")
