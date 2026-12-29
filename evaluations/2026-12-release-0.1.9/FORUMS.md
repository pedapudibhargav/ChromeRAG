# WCXB forum pages by platform (51 test pages)

Made by `scripts/forum_comparison.py`; do not edit.

- Computed after the fact (post hoc) from saved per-page scores of the 0.1.5 evaluation; no new scoring.
- The WCXB test split was consulted while ChromeRAG was developed, so this is not clean held-out evidence.
- Platforms come from the project's own detector, whose rule was reordered after a first look (SUPPLEMENT.md, Table S4).
- On the one Discourse page both tools return nothing useful (F1 0.000), so its difference of zero says nothing.
- Most platforms have one to three pages: read those rows as single cases, not as results about the platform.
- Word-level scores. Intervals: 95%, sites resampled, 5,000 draws, seed 0; none below 5 sites.

## All 51 pages

| Metric | ChromeRAG 0.1.5 | Other tool | Difference | 95% interval |
|---|---:|---:|---:|---|
| F1 against Trafilatura 2.2.0, comments on | 0.866 | 0.763 | +0.103 | [+0.053, +0.165] |
| recall against Trafilatura 2.2.0, comments on | 0.929 | 0.778 | +0.151 | [+0.081, +0.218] |
| precision against Trafilatura 2.2.0, comments on | 0.835 | 0.818 | +0.016 | [−0.032, +0.083] |
| F1 against rs-trafilatura 0.1.1 | 0.866 | 0.836 | +0.029 | [−0.042, +0.126] |
| recall against rs-trafilatura 0.1.1 | 0.929 | 0.859 | +0.070 | [−0.014, +0.174] |
| precision against rs-trafilatura 0.1.1 | 0.835 | 0.900 | −0.065 | [−0.115, −0.001] |

## Platforms, against Trafilatura with comments on

| Platform | Pages, sites | ChromeRAG F1 | Trafilatura F1 | Difference | 95% interval |
|---|---:|---:|---:|---:|---|
| xenforo | 14, 14 | 0.919 | 0.735 | +0.183 | [+0.105, +0.265] |
| stackexchange | 11, 2 | 0.861 | 0.805 | +0.056 | none (under 5 sites) |
| bbpress | 6, 3 | 0.934 | 0.885 | +0.049 | none (under 5 sites) |
| not_identified | 4, 4 | 0.959 | 0.736 | +0.223 | none (under 5 sites) |
| vbulletin | 3, 3 | 0.865 | 0.631 | +0.234 | none (under 5 sites) |
| jforum | 2, 1 | 0.920 | 0.562 | +0.358 | none (under 5 sites) |
| phpbb | 2, 2 | 0.799 | 0.691 | +0.108 | none (under 5 sites) |
| vanilla | 2, 2 | 0.848 | 0.920 | −0.072 | none (under 5 sites) |
| wpforo | 2, 2 | 0.880 | 0.935 | −0.054 | none (under 5 sites) |
| discourse | 1, 1 | 0.000 | 0.000 | +0.000 | none (under 5 sites) |
| gainsight_insided | 1, 1 | 0.600 | 0.988 | −0.387 | none (under 5 sites) |
| invision | 1, 1 | 0.453 | 0.812 | −0.359 | none (under 5 sites) |
| khoros | 1, 1 | 0.920 | 0.960 | −0.039 | none (under 5 sites) |
| ubbthreads | 1, 1 | 0.910 | 0.619 | +0.291 | none (under 5 sites) |

## Platform seen in training or not

| Group | Pages, sites | ChromeRAG F1 | Trafilatura F1 | Difference | 95% interval |
|---|---:|---:|---:|---:|---|
| seen_in_training_forum_pages | 34, 25 | 0.843 | 0.738 | +0.106 | [+0.053, +0.185] |
| not_seen_in_training | 13, 9 | 0.895 | 0.836 | +0.059 | [−0.071, +0.187] |
| not_identified | 4, 4 | 0.959 | 0.736 | +0.223 | none (under 5 sites) |

ChromeRAG scores lower on: vanilla, wpforo, gainsight_insided, invision, khoros.
