export type Exam = "NEET" | "AIPMT"

export type Subject = "physics" | "chemistry" | "biology" | "botany" | "zoology"

// one option, several accepted options, or null when the question was dropped
export type CorrectOption = number | number[] | null

export interface Question {
  id: string
  year: number
  exam: Exam
  subject: Subject
  number: number
  image: string
  width?: number
  height?: number
  correct: CorrectOption
  // only set on the temporary sample data
  text?: string
  options?: string[]
}

export interface Paper {
  id: string
  year: number
  exam: Exam
  title: string
  questions: Question[]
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
