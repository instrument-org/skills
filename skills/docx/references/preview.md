# Look at the pages without LibreOffice

The browser lays the document out as Instrument shows Word files. It needs a network connection.

```bash
python "<docx-skill-path>/scripts/preview.py" <job>/report.docx --output <job>/report.preview.html
agent-browser open <job>/report.preview.html
agent-browser wait --fn "document.body.dataset.ready || document.body.dataset.error"
agent-browser pdf <job>/report.preview.pdf
python "<docx-skill-path>/scripts/render-pages.py" <job>/report.preview.pdf --output <job>/report-pages
```

`render-pages.py` exits 1 with a `FAIL overflow` line for each page whose text runs past its bottom margin. Word moves that text to the next page, so the document is longer than the preview shows. If `document.body.dataset.error` is set or the page never becomes ready, the preview did not work.
