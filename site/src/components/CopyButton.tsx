import { CheckIcon, CopyIcon } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

/** Copies `text`. `label` says what is copied, for screen readers. */
export function CopyButton({ text, label, className }: { text: string; label: string; className?: string }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle")
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setState("done")
    } catch {
      setState("failed")
    }
    setTimeout(() => setState("idle"), 2000)
  }
  return (
    <Button variant="outline" size="sm" className={cn("needs-js", className)} onClick={copy} aria-label={`Copy ${label}`}>
      {state === "done" ? <CheckIcon aria-hidden /> : <CopyIcon aria-hidden />}
      <span aria-live="polite">{state === "done" ? "Copied" : state === "failed" ? "Press Ctrl+C" : "Copy"}</span>
    </Button>
  )
}
