// Temporary data copied from the old static page so the pages can be checked.
// Replaced by data/papers/*.json once the real papers are cropped.

import type {
  Exam,
  Paper,
  PaperIndexEntry,
  Question,
  Subject,
} from "@/lib/types"

const QUESTIONS_PER_PAPER = 180

const neetYears = [
  { year: 2026, sets: ["Paper 1"] },
  { year: 2025, sets: ["Paper 1", "Paper 2"] },
  { year: 2024, sets: ["Paper 1"] },
  { year: 2023, sets: ["Paper 1"] },
  { year: 2022, sets: ["Paper 1"] },
  { year: 2021, sets: ["Paper 1"] },
  { year: 2020, sets: ["Paper 1"] },
  { year: 2019, sets: ["Paper 1"] },
  { year: 2018, sets: ["Paper 1"] },
  { year: 2017, sets: ["Paper 1"] },
  { year: 2016, sets: ["Phase 1", "Phase 2"] },
]

const aipmtYears = [
  { year: 2015, sets: ["Preliminary", "Final"] },
  { year: 2014, sets: ["Paper 1"] },
  { year: 2013, sets: ["Paper 1"] },
  { year: 2012, sets: ["Paper 1"] },
  { year: 2011, sets: ["Paper 1"] },
  { year: 2010, sets: ["Paper 1"] },
  { year: 2009, sets: ["Paper 1"] },
  { year: 2008, sets: ["Paper 1"] },
  { year: 2007, sets: ["Paper 1"] },
  { year: 2006, sets: ["Paper 1"] },
  { year: 2005, sets: ["Paper 1"] },
  { year: 2004, sets: ["Paper 1"] },
  { year: 2003, sets: ["Paper 1"] },
  { year: 2002, sets: ["Paper 1"] },
  { year: 2001, sets: ["Paper 1"] },
  { year: 2000, sets: ["Paper 1"] },
]

const baseQuestions = [
  {
    text: "Which of the following is the correct sequence of events in the lytic cycle of a bacteriophage?",
    options: [
      "Adsorption → Penetration → Replication → Lysis → Release",
      "Penetration → Adsorption → Replication → Release → Lysis",
      "Adsorption → Replication → Penetration → Lysis → Release",
      "Lysis → Adsorption → Penetration → Replication → Release",
    ],
    answer: 0,
  },
  {
    text: "The process by which mRNA directs protein synthesis with the help of tRNA is called:",
    options: ["Transcription", "Replication", "Translation", "Transduction"],
    answer: 2,
  },
  {
    text: "Which enzyme is responsible for the unwinding of the DNA double helix during replication?",
    options: ["DNA polymerase", "Primase", "Helicase", "Ligase"],
    answer: 2,
  },
  {
    text: "In humans, the sex of the offspring is determined by:",
    options: [
      "The mother's X chromosome",
      "The father's sex chromosome",
      "The temperature during embryogenesis",
      "Maternal hormones",
    ],
    answer: 1,
  },
  {
    text: "Which of the following is NOT a characteristic of cancer cells?",
    options: [
      "Contact inhibition",
      "Uncontrolled cell division",
      "Angiogenesis",
      "Metastasis",
    ],
    answer: 0,
  },
  {
    text: "The site of photosynthesis in eukaryotic cells is the:",
    options: [
      "Mitochondria",
      "Chloroplast",
      "Endoplasmic reticulum",
      "Golgi apparatus",
    ],
    answer: 1,
  },
  {
    text: "Which hormone is responsible for the regulation of blood calcium levels?",
    options: ["Insulin", "Thyroxine", "Parathyroid hormone", "Cortisol"],
    answer: 2,
  },
  {
    text: "In Mendelian genetics, the law of independent assortment applies when genes are located on:",
    options: [
      "The same chromosome",
      "Different non-homologous chromosomes",
      "Adjacent positions on the same chromosome",
      "The sex chromosomes only",
    ],
    answer: 1,
  },
  {
    text: "Which of the following is a correct matching of a microbe and its industrial application?",
    options: [
      "Aspergillus niger — Lactic acid",
      "Saccharomyces cerevisiae — Antibiotics",
      "Trichoderma polysporum — Cyclosporin A",
      "Clostridium butylicum — Citric acid",
    ],
    answer: 2,
  },
  {
    text: "The secondary structure of proteins is stabilised primarily by:",
    options: [
      "Peptide bonds",
      "Disulfide bridges",
      "Hydrogen bonds",
      "Ionic interactions",
    ],
    answer: 2,
  },
]

function slug(value: string) {
  return value.toLowerCase().replace(/\s+/g, "-")
}

function subjectFor(number: number): Subject {
  if (number <= 45) return "physics"
  if (number <= 90) return "chemistry"
  return "biology"
}

function buildIndex(
  years: { year: number; sets: string[] }[],
  exam: Exam
): PaperIndexEntry[] {
  return years.flatMap(({ year, sets }) =>
    sets.map((set) => ({
      id: set === "Paper 1" ? String(year) : `${year}-${slug(set)}`,
      year,
      exam,
      title: set === "Paper 1" ? `${exam} ${year}` : `${exam} ${year} — ${set}`,
      questionCount: QUESTIONS_PER_PAPER,
      available: true,
    }))
  )
}

export const sampleIndex: PaperIndexEntry[] = [
  ...buildIndex(neetYears, "NEET"),
  ...buildIndex(aipmtYears, "AIPMT"),
]

export function samplePaper(entry: PaperIndexEntry): Paper {
  const questions: Question[] = []
  for (let number = 1; number <= entry.questionCount; number++) {
    const base = baseQuestions[(number - 1) % baseQuestions.length]
    questions.push({
      id: `${entry.id}-q${number}`,
      year: entry.year,
      exam: entry.exam,
      subject: subjectFor(number),
      number,
      image: "",
      correct: base.answer + 1,
      text: `Q${number}. ${base.text}`,
      options: base.options,
    })
  }
  return {
    id: entry.id,
    year: entry.year,
    exam: entry.exam,
    title: entry.title,
    questions,
  }
}
