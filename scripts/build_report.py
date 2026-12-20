"""Build the submission PDFs from Markdown (report/REPORT.md and the evidence in results/).

    python3 scripts/build_report.py                      # report/*.pdf (in the public repo, no student id)
    python3 scripts/build_report.py --student-id 123     # submission/*.pdf (git-ignored), id in the byline

Needs `markdown` and `playwright` with Google Chrome (not project dependencies: this is a document tool).
Outputs:
    report/REPORT.pdf       the explanation document (brief §6, up to four pages)
    report/SUBMISSION.pdf   the explanation document followed by the appendices: scenario table,
                            clarification transcripts, the two final reports and the tool-call log
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REPORT, RESULTS = ROOT / "report", ROOT / "results"

CSS = """
@page { size: A4; margin: 14mm 15mm 15mm 15mm; }
body { font-family: 'Arial Hebrew', Arial, 'Helvetica Neue', sans-serif; font-size: 10.3pt; line-height: 1.48;
  color: #1f2937; direction: rtl; }
section.ltr { direction: ltr; }
p, li, td, th, h1, h2, h3, h4 { unicode-bidi: plaintext; text-align: start; }
h1 { font-size: 19pt; margin: 0 0 4pt; color: #0f172a; }
h2 { font-size: 13pt; margin: 13pt 0 5pt; padding-bottom: 3pt; border-bottom: 1px solid #cbd5e1; color: #0f172a;
  break-after: avoid; }
h3 { font-size: 11.2pt; margin: 10pt 0 3pt; color: #0f172a; break-after: avoid; }
h4 { font-size: 10.4pt; margin: 8pt 0 2pt; }
p { margin: 4.5pt 0; } ul, ol { margin: 4pt 0; padding-inline-start: 18pt; } li { margin: 2pt 0; }
a { color: #1d4ed8; }
code { font-family: Menlo, 'SF Mono', monospace; font-size: 8.6pt; background: #f1f5f9; padding: 0.5pt 3pt;
  border-radius: 3px; direction: ltr; unicode-bidi: isolate; }
pre { direction: ltr; text-align: left; background: #f1f5f9; padding: 7pt 10pt; border-radius: 5px; }
pre code { background: none; padding: 0; unicode-bidi: normal; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 8pt; font-size: 9pt; line-height: 1.38; }
th, td { border: 1px solid #cbd5e1; padding: 3.5pt 6pt; vertical-align: top; }
th { background: #eef2f7; font-weight: 700; }
tr { break-inside: avoid; }
img { max-width: 100%; display: block; margin: 5pt auto 2pt; }
blockquote { margin: 3pt 0 6pt; padding: 3pt 10pt; background: #f8fafc; border-inline-start: 3px solid #94a3b8;
  unicode-bidi: plaintext; }
blockquote p { margin: 1pt 0; }
.page-break { break-after: page; }
.appendix-title { font-size: 17pt; font-weight: 700; color: #0f172a; margin: 0 0 3pt; }
.appendix-note { color: #475569; font-size: 9.6pt; margin-bottom: 8pt; }
.doc { border: 1px solid #cbd5e1; border-radius: 6px; padding: 4pt 12pt 8pt; margin: 6pt 0 12pt; }
.doc h1 { font-size: 13.5pt; line-height: 1.35; } .doc h2 { font-size: 12pt; } .doc h3 { font-size: 10.6pt; }
.trace table { font-size: 6.9pt; line-height: 1.3; table-layout: fixed; word-break: break-word; }
.trace th:nth-child(1), .trace td:nth-child(1) { width: 3%; } .trace th:nth-child(2) { width: 7%; }
.trace th:nth-child(3) { width: 11%; } .trace th:nth-child(4) { width: 16%; } .trace th:nth-child(5) { width: 23%; }
.trace th:nth-child(6) { width: 23%; } .trace th:nth-child(7) { width: 8%; } .trace th:nth-child(8) { width: 9%; }
.trace h1 { font-size: 13pt; margin-top: 12pt; }
.trace td { unicode-bidi: plaintext; }
"""

BREAK = '<div class="page-break"></div>'


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def appendix(letter: str, title: str, note: str) -> str:
    return f'<div class="appendix-title">נספח {letter}: {title}</div><div class="appendix-note">{note}</div>'


def doc(path: Path, cls: str = "doc", direction: str = "rtl", demote: bool = True) -> str:
    return f'<section class="{cls} {direction}">{md(read(path))}</section>'


def page(body: str) -> str:
    return (f'<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f"<body>{body}</body></html>")


def render(html: str, out: Path) -> int:
    tmp = REPORT / f"_{out.stem}.html"  # next to the images it links to
    tmp.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        tab = browser.new_page()
        tab.goto(tmp.as_uri())
        tab.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()
    tmp.unlink()
    return len(re.findall(rb"/Type\s*/Page[^s]", out.read_bytes()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--student-id", default="", help="add the id to the byline and write to submission/")
    args = ap.parse_args()
    out = REPORT
    source = read(REPORT / "REPORT.md")
    if args.student_id:  # the copies that are handed in; kept out of the public repository
        out = ROOT / "submission"
        out.mkdir(exist_ok=True)
        assert "מגיש: רועי סיון" in source
        source = source.replace("מגיש: רועי סיון", f"מגיש: רועי סיון, ת\"ז {args.student_id} (הגשה ביחיד)")
    explanation = md(source)
    print("REPORT.pdf pages:", render(page(explanation), out / "REPORT.pdf"))

    runs = [("run1_vague_request", "הרצה מלאה 1: בקשה כללית (תרחישים 1 ו-2), חיפוש אמיתי"),
            ("run2_detailed_request", "הרצה מלאה 2: בקשה מפורטת (תרחיש 4), חיפוש אמיתי"),
            ("scenario3_direction_change", "תרחיש 3: בחירת כיוון בנקודה ג, חיפוש אמיתי")]
    parts = [explanation, BREAK,
             appendix("א", "טבלת תוצאות של ששת תרחישי הקבלה", "המקור: <code>results/scenarios.md</code>."),
             md(read(RESULTS / "scenarios.md").split("\n", 1)[1]), BREAK,
             appendix("ב", "תמלילי ההבהרות",
                      "לכל עצירה: המצב שנשמר באותו רגע, מה שהמנהל שאל ומה שהמשתמש ענה. אחריהן כל גרסאות התוכנית, "
                      "החיפושים שרצו בפועל ויומן ההחלטות של המנהל. התמלילים נוצרו מהמצב השמור "
                      "(<code>results/&lt;run&gt;/transcript.md</code>).")]
    for folder, title in runs:
        parts += [f"<h2>{title}</h2>", doc(RESULTS / folder / "transcript.md", direction="ltr")]
    parts += [BREAK, appendix("ג", "הדוח הסופי של הרצה 1 (בקשה כללית עם הבהרות)",
                              "הדוח כפי שהוצג בממשק, עם חיפוש אמיתי. <code>results/run1_vague_request/report.md</code>"),
              doc(RESULTS / "run1_vague_request" / "report.md"), BREAK,
              appendix("ד", "הדוח הסופי של הרצה 2 (בקשה מפורטת)",
                       "הדוח כפי שהוצג בממשק, עם חיפוש אמיתי. <code>results/run2_detailed_request/report.md</code>"),
              doc(RESULTS / "run2_detailed_request" / "report.md"), BREAK,
              appendix("ה", "יומן קריאות הכלי",
                       "כל שורה היא אירוע אחד: קלט, תמצית פלט, מצב השיחה אחרי האירוע, המונים וכשלים. היומן הגולמי "
                       "נמצא ב-<code>log.jsonl</code> בכל תיקייה, והיומנים של שאר התרחישים ב-<code>trace.md</code>. "
                       "מוצגים כאן שלושה יומנים: שתי ההרצות המלאות (חיפוש אמיתי) ותרחיש 6א (כשל חיפוש, חיפוש מדומה).")]
    for folder in ("run1_vague_request", "scenario3_direction_change", "run2_detailed_request",
                   "scenario6_failures_and_limits/a_failed_and_empty_search"):
        parts.append(doc(RESULTS / folder / "trace.md", cls="trace", direction="ltr"))
    parts += [BREAK, appendix("ו", "קוד, הפעלה וסרטון", "מה עוד מוגש ואיך משחזרים את התוצאות."), md("""
| תוצר | היכן |
|---|---|
| קוד המקור, הנחיות המנהל, הגדרות הכלים, הממשק ושמירת המצב | <https://github.com/RoeeSivan/deep_research> |
| README: התקנה, פקודת הפעלה, גרסאות ספריות, מודל, משתני סביבה ומגבלות ריצה | `README.md`, `.env.example` |
| שני הדוחות הסופיים | `results/run1_vague_request/report.md`, `results/run2_detailed_request/report.md` (נספחים ג, ד) |
| תמלילי ההבהרות | `results/*/transcript.md` (נספח ב) |
| טבלת ששת תרחישי הקבלה | `results/scenarios.md` (נספח א) |
| יומן קריאות הכלי | `results/*/log.jsonl`, `results/*/trace.md` (נספח ה) |
| סרטון הדגמה (2:40 דקות, עם קריינות בעברית) | `hw2_demo_narrated.mp4`, מצורף להגשה בתוך קובץ ה-ZIP |

הסרטון צולם מול הממשק עם חיפוש אמיתי. הוא מציג בקשה כללית, שאלות בנקודה א, תוכנית v1, מחקר שני שנפתח בזמן שהראשון
ממתין, חזרה למחקר הראשון, תשובה שמשנה את התוכנית ל-v2, אישור, חיפוש, דוח ויומן החלטות. קטעי ההמתנה למודל הואצו
והם מסומנים בכיתוב. הקריינות מלווה את הכיתוביות ומסבירה כל שלב (קול סינתטי, he-IL-AvriNeural).

שחזור:

```
uv sync
cp .env.example .env                        # ANTHROPIC_API_KEY
uv run pytest                               # 69 tests, no API calls
uv run python app.py                        # the UI, real web search
uv run python scripts/run_scenarios.py      # acceptance scenarios + both full runs
```
""")]
    print("SUBMISSION.pdf pages:", render(page("\n".join(parts)), out / "SUBMISSION.pdf"))


if __name__ == "__main__":
    main()
