"use client"

// rendered in the browser too, so the year stays right without a rebuild
export function CurrentYear() {
  return <span suppressHydrationWarning>{new Date().getFullYear()}</span>
}
