declare const __VERSION__: string

export const VERSION = __VERSION__
export const ORIGIN = "https://pedapudibhargav.github.io"
export const REPO = "https://github.com/pedapudibhargav/ChromeRAG"
export const EVAL = `${REPO}/tree/main/evaluations/2026-11-final`
export const PAPER_DOI = "10.1016/j.softx.2026.103360"
export const PAPER = `https://doi.org/${PAPER_DOI}`
export const SOFTWARE_DOI = "10.5281/zenodo.22970289"
export const SOFTWARE = `https://doi.org/${SOFTWARE_DOI}`
export const PYPI = "https://pypi.org/project/chromerag/"
export const ORCID = "https://orcid.org/0009-0002-8523-8415"
export const WCXB = "https://arxiv.org/abs/2605.21097"
export const SPLIT_COMMIT_NOTE = "WCXB test split, 511 pages, version 0.1.5"

/** Address of a page or file of this site. */
export const at = (path = "") => `${import.meta.env.BASE_URL}${path}`
export const source = (path: string) => `${REPO}/blob/main/${path}`

export const PAPER_TITLE = "ChromeRAG: A learned boilerplate filter for web RAG ingestion"

export const BIBTEX = `@article{peddapudi2027chromerag,
  author  = {Peddapudi, Bhargava Chary},
  title   = {{ChromeRAG}: A learned boilerplate filter for web {RAG} ingestion},
  journal = {SoftwareX},
  volume  = {37},
  pages   = {103360},
  year    = {2027},
  doi     = {${PAPER_DOI}}
}`

export const RIS = `TY  - JOUR
AU  - Peddapudi, Bhargava Chary
TI  - ${PAPER_TITLE}
T2  - SoftwareX
VL  - 37
SP  - 103360
PY  - 2027
DO  - ${PAPER_DOI}
UR  - ${PAPER}
ER  - `

export const PLAIN = `B. C. Peddapudi, ${PAPER_TITLE}, SoftwareX 37 (2027) 103360. ${PAPER}`
