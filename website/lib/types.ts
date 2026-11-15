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
