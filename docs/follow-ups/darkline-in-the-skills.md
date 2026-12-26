# How the pdf, docx and powerpoint skills hold up on Darkline

**Status:** open · **Check after:** 2027-03-01 · **Last checked:** never

## What we're waiting to learn

Since 2026-12 the pdf skill sends everything done to an existing PDF through the app's `darkline` command (reading, OCR, forms, redaction, edits, merges, rendering), and the pdf, docx and powerpoint scripts render and check pages with it in place of PyMuPDF. Creating documents stayed with HTML printed by the browser and ReportLab. Evals passed on Claude Haiku 5.5, but evals cover a handful of documents; we want to know how it does on the PDFs people actually bring.

Whether Darkline should move into the app's own screens is the app repository's follow-up (`docs/follow-ups/darkline-in-the-app.md` there).

## The signal

- **Redaction:** `darkline redact` is marked EXPERIMENTAL. Any report of text surviving a redaction the skill said was done is the most serious finding here. Also watch Darkline's releases for the label coming off.
- **Areas on the wrong copy of a picture:** before 1.5.21, `darkline redact` blacks out the areas of all its pages on every scanned page among them, and where a page shows one picture twice it covers the wrong place on one copy and can leave what was to be covered in the file, saying `verified` ([anomalyco/darkline#790](https://github.com/anomalyco/darkline/issues/790)). `redact.py` works around both (`one_copy_at_a_time`, and one command per page with images); once the app pins 1.5.21 or later, both can go.
- **Commands that fail:** transcripts where a `darkline` command errors, and whether the agent recovered with another `darkline` command, fell back to a Python library, or gave up. Many fallbacks to Python on one kind of document means the recipe or Darkline is missing something.
- **Forms:** fills where a value came back blank or a calculated field was wrong (1.0.0 blanked values that form scripts reset; 1.1.1 fixed it).
- **Scans on Linux:** `darkline ocr` reads nothing there until Darkline downloads its own models.

## Where to look

Problem reports whose transcripts load the pdf, docx or powerpoint skill; the app repository's PDF evals (`packages/workspace/evals/cases/pdf-skill.ts`), rerun on each Darkline bump; Darkline's release notes.

## What each answer means

- Few failures and recoveries within Darkline: keep the skills as they are.
- A redaction that left text: take `redact` out of the skill's table until it is fixed upstream, and redact by rendering pages to images.
- Repeated fallbacks to Python for one kind of task: write the missing recipe, or report it upstream with a sample.
- Darkline stalls (no releases, bugs piling up): keep the pin while it works and note which recipes would need another tool.

## Result
