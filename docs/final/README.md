# Final report – how to contribute

You only write **Markdown**. Part E converts it to LaTeX and builds `group_4_final_report.pdf`.

```
docs/final/
  sections/common.md        shared chapters (description, architecture, installation, …) – Part E drafts, all review
  sections/contributions.md contribution table – fill in ONLY your own row
  sections/a.md … e.md      one file per part
  screenshots/<part>/       PNGs saved by the Playwright E2E tests (nn_page.png)
  latex/main.tex            report structure (ROADMAP §4) – do not write content here
  latex/preamble.tex        same look as the design report (Times, cover, headers)
  latex/generated/          output of the build – never edit
  scripts/build_report.py   Markdown -> LaTeX (pandoc), table list, overleaf.zip, PDF
  scripts/table_list.py     "final list of tables" generated from db/schema.sql
```

## Writing your part file

Keep the top-level headings of the template – each one is placed in a different chapter:

| `# Heading` in your file | Goes to |
|---|---|
| `# Implementation` | 5 Implementation details (one `## Feature` per feature) |
| `# Advanced database components` | 6 Advanced components in action (one `## name` per view / trigger / constraint) |
| `# Limitations` | 5 Problems and limitations |
| `# Customer guide`, `# Company guide`, `# Administrator guide` | 7 User's manual |
| `# Contributions` (optional, free text) | 2 Contributions, below the table |
| `# Table changes` (optional) | 4 Final list of tables |

Descriptive headings also work as long as they contain the key words, e.g. `# Implementation details: search` or
`# User's manual: customer guide` (see `ALIASES` in `scripts/build_report.py`). Delete headings you do not need.
Inside a block, use `##` and `###` for your own headings – the build shifts them to the right level. HTML comments `<!-- … -->` are removed.

- Screenshots: `![Search results](../screenshots/b/02_search.png)` (relative to your `.md` file, so it also
  shows in GitHub's preview).
- SQL: fenced code blocks with a language: ```` ```sql ````.
- Tables: normal Markdown pipe tables.
- Inline code: `` `trg_check_ticket` ``.

Check your file (unknown headings, missing images) – needs only Python:

```bash
python docs/final/scripts/build_report.py --check
```

## Building (Part E)

```bash
brew install pandoc                          # once (or apt / choco)
python docs/final/scripts/build_report.py    # -> latex/generated/*.tex, docs/final/overleaf.zip, PDF if latexmk exists
```

Without a local TeX installation, upload `docs/final/overleaf.zip` to Overleaf and compile `main.tex`.
