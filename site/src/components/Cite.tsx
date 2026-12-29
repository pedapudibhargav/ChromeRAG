import { Code } from "@/components/Code"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { BIBTEX, PLAIN, RIS } from "@/lib/site"

const FORMATS = [
  { id: "bibtex", name: "BibTeX", text: BIBTEX },
  { id: "ris", name: "RIS (Zotero, EndNote)", text: RIS },
  { id: "plain", name: "Plain text", text: PLAIN },
]

export function CiteTabs() {
  return (
    <Tabs defaultValue="bibtex" className="min-w-0">
      <TabsList aria-label="Citation format">
        {FORMATS.map((f) => (
          <TabsTrigger key={f.id} value={f.id}>
            {f.name}
          </TabsTrigger>
        ))}
      </TabsList>
      {FORMATS.map((f) => (
        <TabsContent key={f.id} value={f.id}>
          <Code text={f.text} label={`The article, ${f.name}`} wrap />
        </TabsContent>
      ))}
    </Tabs>
  )
}
