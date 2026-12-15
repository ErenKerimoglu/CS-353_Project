"""Build the final report from the Markdown in docs/final/sections/.

    python docs/final/scripts/build_report.py            # convert + table list + PDF (if latexmk exists) + overleaf.zip
    python docs/final/scripts/build_report.py --check    # only check the Markdown files (headings, image paths)

Every sections/<name>.md is split at its top-level "# Heading" lines. Each heading must be one of BLOCKS
below (or contain its key words, see ALIASES); the text under it becomes latex/generated/<name>_<block>.tex,
which main.tex inputs at the right place.
Inside a block, use "##" for your own headings – the script shifts them to the right LaTeX level.

Needs pandoc (brew install pandoc / apt install pandoc). The PDF needs latexmk + a TeX distribution;
without them, upload docs/final/overleaf.zip to Overleaf and compile main.tex there.
"""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FINAL = HERE.parent
ROOT = FINAL.parents[1]
SECTIONS = FINAL / "sections"
LATEX = FINAL / "latex"
GENERATED = LATEX / "generated"
SCREENSHOTS = FINAL / "screenshots"
PDF_NAME = "group_4_final_report.pdf"

# heading in the Markdown -> (block id used by main.tex, heading-level shift)
# shift 0: the block sits directly in a \section, so "##" becomes \subsection
# shift 1: the block sits in a \subsection,       so "##" becomes \subsubsection
BLOCKS = {
    "System description": ("system_description", 0),
    "Contributions": ("contributions", 0),
    "E/R changes": ("er_changes", 0),
    "Table changes": ("table_changes", 0),
    "Architecture": ("architecture", 1),
    "Database access": ("database_access", 1),
    "Constraints and errors": ("constraints_and_errors", 1),
    "Authentication": ("authentication", 1),
    "GUI": ("gui", 1),
    "Implementation": ("implementation", 0),
    "Testing": ("testing", 1),
    "Limitations": ("limitations", 1),
    "Advanced database components": ("advanced_components", 0),
    "Installation and maintenance": ("installation", 1),
    "Customer guide": ("customer_guide", 1),
    "Company guide": ("company_guide", 1),
    "Administrator guide": ("administrator_guide", 1),
    "AI note": ("ai_note", 0),
}

# Descriptive headings are accepted too: the first rule whose words occur in the heading decides
# (e.g. "# Implementation details: search and reviews" -> Implementation, "# User's manual: customer guide").
ALIASES = [
    ("contribution", "Contributions"),
    ("list of tables", "Table changes"),
    ("e/r", "E/R changes"),
    ("advanced", "Advanced database components"),
    ("customer guide", "Customer guide"),
    ("company guide", "Company guide"),
    ("admin", "Administrator guide"),
    ("limitation", "Limitations"),
    ("testing", "Testing"),
    ("implementation", "Implementation"),
    ("installation", "Installation and maintenance"),
]


def canonical(title: str) -> str | None:
    if title in BLOCKS:
        return title
    low = title.lower()
    for words, name in ALIASES:
        if words in low:
            return name
    return None


_HEADING = re.compile(r"^# (.+?)\s*$", re.M)
_FENCE = re.compile(r"^```.*?^```", re.M | re.S)
_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


def split_blocks(md_path: Path) -> tuple[dict[str, tuple[str, int]], list[str]]:
    """{block_id: (markdown, shift)} and a list of problems found."""
    text = md_path.read_text(encoding="utf-8")
    # ignore "# ..." lines inside code fences
    masked = _FENCE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    heads = list(_HEADING.finditer(masked))
    problems, blocks = [], {}
    if heads and text[:heads[0].start()].strip():
        lead = text[:heads[0].start()].strip()
        if not lead.startswith("<!--") or not lead.endswith("-->"):
            problems.append(f"{md_path.name}: text before the first '# Heading' is ignored")
    for i, h in enumerate(heads):
        title = h.group(1).strip()
        body = text[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        name = canonical(title)
        if name is None:
            problems.append(f"{md_path.name}: unknown heading '# {title}' – use one of: {', '.join(BLOCKS)}")
            continue
        block_id, shift = BLOCKS[name]
        if block_id in blocks:
            problems.append(f"{md_path.name}: '# {title}' appears twice")
            continue
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S).strip()
        if body:
            blocks[block_id] = (body, shift)
            for img in _IMAGE.findall(body):
                if not (md_path.parent / img).exists() and not (FINAL / img).exists():
                    problems.append(f"{md_path.name}: image '{img}' not found "
                                    f"(write it relative to the .md file, e.g. ../screenshots/b/01_search.png)")
    return blocks, problems


def pandoc(markdown: str, shift: int) -> str:
    # images are written relative to sections/*.md ("../screenshots/..."); LaTeX finds "screenshots/..." through
    # \graphicspath both locally (latex/../) and in overleaf.zip (./)
    markdown = markdown.replace("](../screenshots/", "](screenshots/")
    cmd = ["pandoc", "-f", "markdown-auto_identifiers", "-t", "latex", "--listings", "--wrap=preserve",
           f"--lua-filter={HERE / 'inline_code.lua'}"]
    if shift:
        cmd.append(f"--shift-heading-level-by={shift}")
    return subprocess.run(cmd, input=markdown, capture_output=True, text=True, check=True).stdout


def build_overleaf_zip():
    target = FINAL / "overleaf.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("main.tex", "preamble.tex", "er_diagram.pdf"):
            if (LATEX / f).exists():
                z.write(LATEX / f, f)
        for f in sorted(GENERATED.glob("*.tex")):
            z.write(f, f"generated/{f.name}")
        for f in sorted(SCREENSHOTS.rglob("*.png")):
            z.write(f, f"screenshots/{f.relative_to(SCREENSHOTS)}")
    print(f"Overleaf project -> {target.relative_to(ROOT)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only check the Markdown files")
    args = ap.parse_args(argv)

    all_blocks, problems = {}, []
    for md in sorted(SECTIONS.glob("*.md")):
        blocks, probs = split_blocks(md)
        all_blocks[md.stem] = blocks
        problems += probs
    for p in problems:
        print("WARNING:", p)
    if args.check:
        filled = {k: sorted(v) for k, v in all_blocks.items()}
        for name, ids in filled.items():
            print(f"{name + '.md':18} {', '.join(ids) if ids else '(empty)'}")
        return 1 if problems else 0

    if shutil.which("pandoc") is None:
        sys.exit("pandoc is not installed (brew install pandoc / apt install pandoc / choco install pandoc).")

    if GENERATED.exists():
        shutil.rmtree(GENERATED)
    GENERATED.mkdir(parents=True)
    for name, blocks in all_blocks.items():
        for block_id, (markdown, shift) in blocks.items():
            (GENERATED / f"{name}_{block_id}.tex").write_text(pandoc(markdown, shift), encoding="utf-8")
    print(f"converted {sum(len(b) for b in all_blocks.values())} blocks from {len(all_blocks)} files")

    subprocess.run([sys.executable, str(HERE / "table_list.py")], check=True)

    er = LATEX / "er_diagram.pdf"
    if not er.exists():
        shutil.copy(ROOT / "docs" / "design" / "latex" / "er_diagram.pdf", er)
        print("er_diagram.pdf copied from the design report (re-export it if the E/R diagram changed)")

    build_overleaf_zip()

    if shutil.which("latexmk"):
        subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
                       cwd=LATEX, check=True)
        shutil.copy(LATEX / "main.pdf", FINAL / PDF_NAME)
        print(f"PDF -> {(FINAL / PDF_NAME).relative_to(ROOT)}")
    else:
        print("latexmk not found: compile overleaf.zip on Overleaf and name the PDF", PDF_NAME)


if __name__ == "__main__":
    sys.exit(main())
