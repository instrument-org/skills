# Look at the slides without LibreOffice

The browser draws the slides as Instrument shows decks. It needs a network connection.

```bash
python "<powerpoint-skill-path>/scripts/preview.py" <job>/deck.pptx
agent-browser open <job>/deck.preview.html
agent-browser wait --fn "document.body.dataset.ready || document.body.dataset.error"
agent-browser pdf <job>/deck.preview.pdf
python "<powerpoint-skill-path>/scripts/thumbnail.py" <job>/deck.preview.pdf <job>/deck-thumbs
```

That writes a grid of every slide; `--cols 1 --width 1200` on the same PDF shows them large. If `document.body.dataset.error` is set or the page never becomes ready, the preview did not work.
