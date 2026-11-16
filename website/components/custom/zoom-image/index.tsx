"use client"

import * as React from "react"
import { Dialog as DialogPrimitive } from "radix-ui"
import { X } from "lucide-react"

import {
  Dialog,
  DialogDescription,
  DialogPortal,
  DialogTitle,
} from "@/components/ui/dialog"

interface ZoomImageProps {
  src: string
  alt: string
  width: number
  height: number
  // what to tap; the original image, or a "View original" button
  children: React.ReactNode
  triggerLabel: string
  triggerClassName?: string
}

// Shows the original question crop full screen; on a phone it can then be
// scrolled sideways and pinched like any picture.
export function ZoomImage({
  src,
  alt,
  width,
  height,
  children,
  triggerLabel,
  triggerClassName,
}: ZoomImageProps) {
  return (
    <Dialog>
      <DialogPrimitive.Trigger asChild>
        <button
          type="button"
          aria-label={triggerLabel}
          className={
            triggerClassName ??
            "block w-full cursor-zoom-in border-none bg-transparent p-0"
          }
        >
          {children}
        </button>
      </DialogPrimitive.Trigger>
      <DialogPortal>
        <DialogPrimitive.Content className="fixed inset-0 z-[999] flex flex-col bg-white outline-none">
          <DialogTitle className="sr-only">{alt}</DialogTitle>
          <DialogDescription className="sr-only">
            The question as printed in the paper. Close to go back.
          </DialogDescription>
          <div className="flex justify-end border-b border-[#e2e8f0] px-3 py-2">
            <DialogPrimitive.Close asChild>
              <button
                type="button"
                aria-label="Close"
                className="flex size-9 cursor-pointer items-center justify-center rounded-[8px] border border-[#e2e8f0] bg-[#f8fafc] text-[#334155]"
              >
                <X className="size-4" aria-hidden />
              </button>
            </DialogPrimitive.Close>
          </div>
          <div className="flex-1 overflow-auto p-3">
            {/* shown at the size it was cropped, which is twice the print size */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={src}
              alt={alt}
              width={width}
              height={height}
              className="mx-auto block h-auto max-w-none"
            />
          </div>
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  )
}
