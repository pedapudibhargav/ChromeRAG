import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { chunks } from "@/data/examples.json"

export function ChunkViewer() {
  return (
    <Tabs defaultValue={chunks[0].id} orientation="vertical" className="mt-8 flex-col gap-5 lg:flex-row lg:gap-10">
      <TabsList aria-label="Example page" className="h-auto! w-full items-stretch lg:w-56 lg:shrink-0 lg:self-start">
        {chunks.map((page) => (
          <TabsTrigger key={page.id} value={page.id} className="h-auto flex-none px-3 py-2 text-left whitespace-normal">
            {page.title}
            <span className="ml-auto font-normal whitespace-nowrap text-muted-foreground">
              {page.chunks.length === 1 ? "1 chunk" : `${page.chunks.length} chunks`}
            </span>
          </TabsTrigger>
        ))}
      </TabsList>
      {chunks.map((page) => (
        <TabsContent key={page.id} value={page.id}>
          <h3 className="without-js mb-2 text-lg">{page.title}</h3>
          <ol className="space-y-5">
            {page.chunks.map((c) => {
              const path = c.embed_text.slice(0, c.embed_text.indexOf("\n"))
              return (
                <li key={c.index} className="border-l-2 border-ours pl-4">
                  <p className="text-sm text-muted-foreground">
                    Chunk {c.index + 1}, {c.words} words
                  </p>
                  <p className="mt-1 font-mono text-[0.82rem] leading-6 font-semibold wrap-anywhere">{path}</p>
                  <pre
                    tabIndex={0}
                    role="region"
                    aria-label={`Text of chunk ${c.index + 1}`}
                    className="mt-1 max-h-[40rem] overflow-auto font-mono text-[0.8rem] leading-6 whitespace-pre-wrap text-muted-foreground wrap-anywhere"
                  >
                    {c.text}
                  </pre>
                </li>
              )
            })}
          </ol>
        </TabsContent>
      ))}
    </Tabs>
  )
}
