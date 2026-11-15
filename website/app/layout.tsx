import type { Metadata } from "next"
import { Inter } from "next/font/google"

import "./globals.css"
import { Footer } from "@/components/custom/footer"
import { Nav } from "@/components/custom/nav"
import { ThemeProvider } from "@/components/theme-provider"
import { getAvailablePapers } from "@/lib/papers"

const inter = Inter({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
})

export const metadata: Metadata = {
  title:
    "MuggleMedico — Official NEET & AIPMT Previous Year Papers (2000–2026)",
  description:
    "MuggleMedico — Official NEET & AIPMT Previous Year Papers (2000–2026). Practice authentic papers exactly as published by examination authorities.",
  keywords: [
    "NEET previous year papers",
    "AIPMT papers",
    "NEET 2024",
    "NEET 2025",
    "NEET question papers",
    "medical entrance",
  ],
  openGraph: {
    title: "MuggleMedico — Official NEET & AIPMT Papers (2000–2026)",
    description:
      "Practice authentic NEET and AIPMT previous year papers exactly as published by the examination authorities.",
  },
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  const papers = getAvailablePapers()

  return (
    <html
      lang="en"
      suppressHydrationWarning
      data-scroll-behavior="smooth"
      className={inter.variable}
    >
      <body>
        <ThemeProvider>
          <Nav papers={papers} />
          {children}
          <Footer />
        </ThemeProvider>
      </body>
    </html>
  )
}
