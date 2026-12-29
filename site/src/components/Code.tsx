import { CopyButton } from "@/components/CopyButton"
import { cn } from "@/lib/utils"

/** A code block with a copy button. Lines that start with # are set back as comments. */
export function Code({
  text,
  label,
  wrap = false,
  copy = true,
  className,
}: {
  text: string
  label: string
  wrap?: boolean
  copy?: boolean
  className?: string
}) {
  const lines = text.split("\n")
  return (
    <div className={cn("min-w-0 overflow-hidden rounded-md border bg-muted", className)}>
      <div className="flex items-center justify-between gap-3 border-b px-4 py-1.5 text-sm text-muted-foreground">
        <span className="min-w-0 truncate">{label}</span>
        {copy && <CopyButton text={text} label={label} />}
      </div>
      <pre
        tabIndex={0}
        role="region"
        aria-label={label}
        className={cn("overflow-x-auto px-4 py-3 font-mono text-[0.84rem] leading-6", wrap && "whitespace-pre-wrap wrap-anywhere")}
      >
        <code>
          {lines.map((line, i) => (
            <span key={i} className={/^\s*#(?!#)/.test(line) ? "text-muted-foreground" : undefined}>
              {line}
              {i < lines.length - 1 ? "\n" : ""}
            </span>
          ))}
        </code>
      </pre>
    </div>
  )
}
