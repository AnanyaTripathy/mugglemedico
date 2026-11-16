export type Exam = "NEET" | "AIPMT"

export type Subject = "physics" | "chemistry" | "biology" | "botany" | "zoology"

// one option, several accepted options, or null when there is no answer
export type CorrectOption = number | number[] | null

export interface Question {
  id: string
  year: number
  exam: Exam
  subject: Subject
  number: number
  image: string
  width: number
  height: number
  correct: CorrectOption
  // set when the question could not be included; the reason is shown instead
  unavailable?: string
  // set when the official key has no valid answer (bonus, dropped)
  note?: string
  // the question as text, when it has been checked; otherwise the image is shown
  content?: QuestionContent | null
}

// Scale the part images were cropped at, in pixels per PDF point.
export const PART_SCALE = 3

// The printed papers use Times, which looks smaller than the site font at the
// same size; line images and figures are enlarged by this much to match.
export const PRINT_TO_SITE = 1.18

export type ContentPart =
  | { t: "text"; html: string }
  | {
      t: "img"
      src: string
      width: number
      height: number
      // height in ems of the question text, and how far it sits below the line
      em: number
      drop: number
      // false for pictures, which keep their white paper in dark mode
      invert: boolean
      // shown on its own line (a table kept as an image)
      block: boolean
    }
  | {
      t: "table"
      rows: string[][]
      // first row is a header ("Column I / Column II", "a b c d")
      header: boolean
      // equal narrow columns, used for "a b c d" style answer codes
      grid: boolean
    }

export interface QuestionContent {
  // font size of the printed question, in points
  size: number
  stem: ContentPart[]
  figure: { src: string; width: number; height: number } | null
  options: ContentPart[][]
}

// As written by scripts/extract_text.py
export type StoredPart =
  | { t: "text"; v: string; r: boolean }
  | {
      t: "img"
      src: string
      w: number
      h: number
      em: number
      drop: number
      invert?: boolean
      block?: boolean
      r: boolean
    }
  | {
      t: "table"
      rows: string[][]
      header?: boolean
      grid?: boolean
      r: boolean
    }

export interface StoredContent {
  status: "text" | "inline" | "figure" | "image"
  size: number
  stem: StoredPart[]
  figure: { src: string; w: number; h: number; r: boolean } | null
  options: StoredPart[][] | null
  reviewed: boolean
}

export interface MissingQuestion {
  number: number
  subject: Subject
  reason: string
}

export interface Paper {
  id: string
  year: number
  exam: Exam
  title: string
  // how the paper prints its options, "1"-"4" unless set
  optionLabels: string[]
  questions: Question[]
}

export interface PaperFile extends Omit<Paper, "optionLabels"> {
  optionLabels?: string[]
  missing?: MissingQuestion[]
}

export interface PaperIndexEntry {
  id: string
  year: number
  exam: Exam
  title: string
  questionCount: number
  available: boolean
}

export interface PaperAnswerKey {
  id: string
  title: string
  questions: Pick<Question, "number" | "subject" | "correct">[]
}

export const SUBJECT_LABELS: Record<Subject, string> = {
  physics: "Physics",
  chemistry: "Chemistry",
  biology: "Biology",
  botany: "Botany",
  zoology: "Zoology",
}

export const SUBJECT_ORDER: Subject[] = [
  "physics",
  "chemistry",
  "biology",
  "botany",
  "zoology",
]
