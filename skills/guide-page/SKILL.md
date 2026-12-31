---
name: guide-page
description: "Use when asked to make a guide, tutorial or lesson someone else can follow: a page of steps where each button writes the right words into a chat for the reader to send, so their agent does the work. Writes one HTML file that works in Instrument (buttons write each step's request into the chat beside the guide and show each step's progress) and anywhere else (buttons copy the words). Also test-runs a guide you wrote."
---

# Guide page

A guide is an Instrument page (`instrument-page` skill) with steps. Each step is something the reader's agent does for them, asked for with one button, or something only the reader can do, ticked by them. A button never sends anything: it writes the step's request into the chat's message box, and the reader reads it, changes it if they like, and sends it. So a guide asks the reader for no permission. The page stays a plain file: send it as a file or share it with the page's own Share button.

Write the page with the `instrument-page` skill, and add the parts below.

Two finished guides show every part in place; read one before writing your first (`<guide-page-skill-path>` is the full path to this skill's folder): `<guide-page-skill-path>/examples/health-records.html` (places, steps the reader ticks, a step with choices, a repeat line) and `<guide-page-skill-path>/examples/tidy-downloads.html` (a script the guide comes with, steps that continue one chat, no place headings). Take their shape, never their words.

<!-- prettier-ignore-start -->
## 1. The declaration

In the page's `<head>`:

```html
<script type="application/json" id="instrument-page">
  { "kind": "guide", "id": "health-records-summary", "version": 1 }
</script>
```

`id` is lowercase letters, digits, dots and dashes, and stays the same across versions: the reader's progress is kept under it. Raise `version` on each change you send.

## 2. Steps

One `section` per step, in order:

```html
<section data-step="test">
  <h2>Make a test file</h2>
  <p>What this step gets them, in a sentence.</p>
  <template data-prompt>The exact words of the step's request.</template>
  <button data-start>Start</button> <span data-status-text></span>
</section>

<section data-step="fix" data-continues="test">
  …<button data-start>Ask in the same chat</button>
  <span data-status-text></span>
</section>

<section data-step="portal">
  <h2>Download your visit summaries</h2>
  <a href="https://…">Show me how</a>
  <button data-done>Done</button> <span data-status-text></span>
</section>
```

- `data-start` writes the `template[data-prompt]` words into the message box of a new chat beside the guide, under a label naming the guide and the step ("Step 1 · Make a test file", from the step's number and `h2`; `data-title` on the section says it another way). With `data-continues="<step>"` they go into the box of the chat that step was sent to. Nothing is sent until the reader sends it.
- While the request waits in the box, the button stays pressable and `data-status-text` reads "Review and send in the chat". Pressing it again takes the reader back to the box. Pressing another step's button puts that request in the box in its place.
- Once sent, the button reads "Working…", then its own word plus "again" when the chat finishes ("Start again", "Get the files again"); `data-again="…"` on the button says it another way. Pressing it again puts the request in the box of the chat the step was sent to, so redoing a step never opens another chat for it. A chat waiting on the reader reads "Answer in the chat", and a stopped one "Try again".
- A link is a plain `<a href>`: in Instrument it opens beside the guide, and anywhere else in a new tab.
- `data-done` is for a step only the reader can do (a setting on their phone, a sign-in).
- `data-optional` on a section is a step the reader can skip: the guide moves on without it.
- `<section data-guide-end hidden>` shows once every step that is not optional is done: say what the reader has now and what they could do next.

### A step with choices

A step can offer several requests, one button each, when the reader picks what to make. Give each button a `data-choice` name and each choice its own words:

```html
<section data-step="make" data-continues="gather" class="g-step">
  …
  <template data-prompt="timeline">Make a timeline of my visits…</template>
  <template data-prompt="medicines">List every medicine in my summaries…</template>
  <template data-prompt="questions">Write questions for my next visit…</template>
  <p class="g-actions">
    <button data-start data-choice="timeline">Timeline</button>
    <button data-start data-choice="medicines">Medicines</button>
    <button data-start data-choice="questions">Questions</button>
    <span data-status-text></span>
  </p>
</section>
```

- The buttons are all filled while it is the step to do. The pressed one is lit while its request waits, with "Review and send in the chat" under the row; the others stay pressable, and pressing one swaps the request in the box.
- A choice the chat is working on shows a spinner, and one that is made reads its own word plus "again" ("Timeline again"). The others stay as they were, so the reader can come back for another.
- Offer only the list. There is no "something else" button: a reader who wants a list of test results changes the words in the message box before sending.
- Label a choice with the word for the thing ("Timeline"), since "again" is added to it.

Steps that only one choice has are marked with the choice they follow, and one line stands in for them until the reader picks:

```html
<section class="g-step g-depends" data-depends="make">
  <div class="g-step-in">
    <span class="g-depends-mark"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="6" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="18" cy="12" r="1.7"/></svg></span>
    <p>One or two steps that depend on what you pick</p>
  </div>
</section>

<section data-step="dates" data-continues="gather" data-path="make:timeline" class="g-step">…</section>
<section data-step="doses" data-continues="gather" data-path="make:medicines" class="g-step">…</section>
<section data-step="save" data-continues="gather" class="g-step">…</section>
```

- `data-path="<step>:<choice>"` shows a step only while that choice is the one last sent; several, separated by spaces, share a step between choices. Step and choice names used this way have no colon or space.
- `data-depends="<step>"` is the line shown, dimmed, until a choice of that step is sent. Put it where the choice's own steps go, and write how many there are. The steps after it, which every choice shares, show dimmed with no button until then, so the reader sees where the guide ends.
- Pressing another choice later changes nothing until its request is sent. Then its steps take the place of the earlier choice's, and the steps after the choice are to do again.
- Number the steps as one path reads (each choice's first own step is 3). Give every choice's path the same count where you can.
- Outside Instrument every path's steps show, and each choice button reads its word and "copy prompt".

The end block names what was made and offers the way back:

```html
<section class="g-step g-end" data-guide-end hidden>
  <div class="g-step-in">
    <span class="g-end-mark">…</span>
    <div class="g-end-body">
      <h2 data-path="make:timeline">You have a timeline of your visits</h2>
      <h2 data-path="make:medicines">You have a list of your medicines</h2>
      <p>The file is in the chat.</p>
      <p class="g-actions"><button data-try-another="make">Try another</button></p>
    </div>
  </div>
</section>
```

`data-path` works on any element, so the end block has a line for each choice. `data-try-another="<step>"` goes back to that step's choices: nothing is sent, the choices not yet made are filled again, and the made one keeps "again". Use one Try another button.

Write each prompt as the reader would say it, complete on its own: the chat is told where the guide page is and what its steps are called, but it may not open the page, and it never sees the other steps' chats.

Another person's agent runs these words on another computer. Say the goal and what the reader has, and let the agent find the rest. Name an exact folder, file, setting or menu only when it is the same for every reader; otherwise describe it ("the folder your patient portal's downloads go to") and put where it usually is in How this guide works, as a hint.

## Words the reader sees

Titles, step sentences, captions and labels read like a well-made app printed them:

- Lead each step with what the reader does, in a sentence or two. Cut what the picture or the button already says.
- Use everyday verbs: opens, has, shows, saves. Not holds, carries, lands, reaches, hears, knows, keeps.
- Say what the reader gets, not how it works underneath ("Your timeline opens as a page", not "The agent writes an HTML file to the work folder").
- No negative contrast ("X, not Y"), no "it" with nothing before it, no clipped telegraph lines that drop the small words.
- Name things the way the apps they live in do (the portal's Downloads page, Finder, the message box), in sentence case.
- What does the work is "the chat" ("the chat asks to use a folder"). The reader never sees the word agent, in the title included.

Prompts are written for an agent: terse and direct.

## 3. How this guide works

The page ends with a foot, open to read and quieter than the steps. It stays, though `instrument-page` cuts notes at the bottom and sections that aren't the unit. Its section headed "How this guide works" has what the chat needs that the reader shouldn't have to say: file formats, where things live, what to show after each change. The reader can read them there, and so can the chat, but it may not open the page: anything a step can't do without goes in that step's prompt too. Write each line as a plain sentence about what the chat does ("The chat works on a copy and never changes a summary you downloaded"), true for both.

```html
<section>
  <div class="g-foot">
    <div data-files hidden>
      <h2>Files in this guide</h2>
      <p>These go with the first request you send.</p>
      <ul class="g-file-list"></ul>
    </div>
    <div>
      <h2>How this guide works</h2>
      <p>Each button writes that step’s request in the chat’s message box. Read it, change anything you like, and send it. The chat also gets this page.</p>
      <ul>
        <li>…</li>
      </ul>
    </div>
  </div>
</section>
```

Leave the `data-files` part out of a guide that comes with no files.

## 4. Files the guide comes with

A script or other file the steps need goes inside the page, so the guide stays one file:

```html
<script type="application/octet-stream" data-guide-file="read_summaries.py" data-encoding="gzip-base64" data-sha256="…" data-about="Reads visit summaries into one table">
…
</script>
```

The content is the file gzipped then base64-encoded, or plain base64 with no `data-encoding`. Instrument adds each file to the first request, as a file chip in the message box the reader can remove. The kit lists them under "Files in this guide", and a row opens the file to read.

A guide has at most 20 files and 8 MB of them unpacked, and the whole page has to stay under 8 MB to be shared as a link; base64 makes each file about a third larger.

## The look

The look is [`guide.css`](guide.css) and the behavior [`kit.js`](kit.js), both in this skill's folder. Never retype or edit either: leave an empty `<style data-guide-css></style>` at the top of `<body>` and an empty `<script data-guide-kit></script>` at the end of it. `fill.mjs` fills both and draws the guide's pictures, before you build the page with `page.mjs`:

```sh
node "<guide-page-skill-path>/fill.mjs" guide.html
```

Run it again after any change to the page; it replaces what it filled before. It prints a FAIL line for each picture it can't draw, and then writes nothing. Write each step in its markup:

```html
<section data-step="test" class="g-step">
  <div class="g-step-in">
    <span class="g-num">1</span>
    <div class="g-body">
      <h2>Make a test file <span class="g-optional">Optional</span></h2>
      <figure class="g-art">…</figure>
      <p>What this step gets them, in a sentence.</p>
      <template data-prompt>…</template>
      <p class="g-actions"><button data-start>Start</button> <span data-status-text></span></p>
    </div>
  </div>
</section>
```

- A step is its number beside its title. `g-optional` after the title marks a step the reader can skip.
- Where steps happen is a heading on the rail, before the first step in that place and again whenever the place changes: `<section class="g-step g-place"><div class="g-step-in"><span class="g-place-mark"><svg>…</svg></span><p>On your phone</p></div></section>`. Write it in the reader's words, at any length ("In Instrument", "In your garage", "On your phone, then in Instrument"), with a small icon of the place. Leave place headings out when every step happens in one place.
- A step, or a run of steps, to repeat gets a line on the rail before it: `<section class="g-step g-loop"><div class="g-step-in"><span class="g-loop-mark"><svg>…</svg></span><p>Repeat steps 4 to 6 until you like the result.</p></div></section>`. When both come before a step, the repeat line goes first.
- A `<figure class="g-pic">` in place of `g-art` is a small tile at the step's side, for a screenshot or a drawing the cards can't make.
- Buttons, labels and the step states take their colors from `guide.css`; add no colors of your own to them.

## Pictures

Every guide has the same kind of artwork: white cards about its subject on one background color. You pick the cards and write a few words, and `fill.mjs` draws them. Put the main picture under the header, where the shared link's preview takes it from, and one in each step it helps:

```html
<section class="hero">
  <figure class="g-art">
    <script type="application/json" data-guide-picture="main">
      {
        "color": "green",
        "cards": [
          { "bubble": { "text": ["Can you", "do better?"], "mine": true } },
          { "bill": { "title": "Phone bill", "was": "$149", "amount": "$113" } }
        ],
        "alt": "A speech bubble asks for a better price. Beside it, a phone bill goes from $149 to $113."
      }
    </script>
  </figure>
</section>
```

A step's picture has cards and an `alt` too, and no `color`:

```html
<figure class="g-art">
  <script type="application/json" data-guide-picture="step">
    {
      "cards": [{ "photo": { "show": "phone", "caption": "Your bill" } }],
      "alt": "A phone, with the words Your bill."
    }
  </script>
</figure>
```

- **Main picture**: what the reader ends up with, in one to three cards. With two, the second is the large one; with three, the middle.
- **Step picture**: one or two cards, one idea. Leave it out of a step it says nothing about.
- **`color`**: one for the whole guide, by its subject: `green` for money and shopping, `blue` for work and files, `sand` for home and family, `clay` for food and health, `moss` for trips and outdoors.
- **`alt`**: a sentence saying what the picture shows, in every picture.

The cards. A title, caption, note or name is one to three words, up to 16 characters:

| Card | Fields |
| --- | --- |
| `photo` | `show`, a drawing's name, or `draw`, your own; `caption`, a word or two |
| `bill` | A bill, receipt or price: `title`, `amount`, `was` for an old amount crossed out, `plain: true` for an amount in black. In a folder it is any paper, by its `title` |
| `bubble` | Something said: `text`, one or two lines of up to 18 characters; `mine: true` for the reader's side, in green |
| `day` | A calendar day: `month`, `day`, `note` |
| `list` | A checklist: `title`, one to four `items` of up to 18 characters, `done`, how many are checked |
| `recording` | A voice recording: `length`, as `"0:42"` |
| `map` | A map with a pin: `place` |
| `folder` | A folder: `name`, and up to three `cards` sticking out of it |

The drawings `show` takes: `pasta`, `salad`, `soup`, `lake`, `beach`, `house`, `people`, `package`, `suitcase`, `bike`, `car`, `plane`, `train`, `passport`, `fridge`, `sofa`, `bed`, `laundry`, `shirt`, `trash`, `key`, `toolbox`, `paint`, `clock`, `umbrella`, `coffee`, `groceries`, `popcorn`, `cake`, `gift`, `plant`, `garden`, `tree`, `dog`, `cat`, `book`, `laptop`, `phone`, `camera`, `headphones`, `envelope`, `briefcase`, `graduation`, `medicine`, `heart`, `sneaker`, `ball`, `dumbbell`, `guitar`, `piggybank`, `coins`.

- Every card is about this guide. Leave out one that could sit in any guide, such as a calendar day in a guide where no date matters.
- With the title covered, the picture still says what the guide is about. That usually takes a photo or a folder.
- Fewer cards are better, and what you make up (names, prices, places) stays plain.
- Pick photo cards side by side with different backgrounds: look at the picture once it is drawn.

When no drawing is your subject, draw it: `"draw": "<rect width='300' height='300' fill='sky'/>…"`. Fill the 300 by 300 square with one color, then build one big thing 180 to 240 wide in the middle, from 5 to 15 plain shapes (`rect`, `circle`, `ellipse`, `path`, `line`, `polygon`, `g`), with single quotes inside the JSON. Name colors in `fill` and `stroke`: `sky`, `mist`, `sun`, `yolk`, `sand`, `clay`, `rust`, `tomato`, `brick`, `leaf`, `moss`, `pine`, `green`, `sea`, `deep`, `wood`, `bark`, `cream`, `white`, `ink`, `steel`, `mint`, `lime`, `blush`, `apricot`, `amber`, `skin`, `tan`, `brown`. Use no words, faces, outlines or gradients, and look at it large before you keep it.

## The kit

[`kit.js`](kit.js), filled in as above, wires the buttons to `window.instrument.guide` in Instrument, and without it turns each request button into Copy prompt and hides Done. It also lists the guide's files in the foot.

### What the kit adds in Instrument

With nothing more in the page, the kit also:

- Turns the step count in the top row into "2 of 4 done" once a step has progress, with a quiet Start over beside it, and puts Start over in the end block too. Start over clears every step at once, on every computer, and the foot of the window offers Undo for a few seconds. Chats the steps went to stay; the next Start opens a new one. Mark the count `<span data-guide-count>4 steps</span>` when it is not the last `span` in `.g-top`.
- Under the title of a guide whose progress last moved over a day ago, shows "Last used Dec 7 · 2 of 4 done" with Start over and Continue, which scrolls to the current step and lights it.
- Scrolls to the current step and lights it when the guide opens with progress, and when it comes back up after its step moved on, never within a few seconds of the reader scrolling.
- Gives each step the anchor `#step-<id>`, from its `data-step`. A link to one (the chat ends a reply with one when it helps) brings the guide up, scrolls to that step and lights it.
- Shows a slim bar at the top once the head scrolls away: the current step's number, name, state and buttons. Pressing its name goes to the step. Once every step is done, the bar of a guide opened from a shared link says so and has Share guide, which copies that link.

None of these show outside Instrument, which keeps no progress.

## Keep it short

Keep only the steps that worked in the chat you are making it from, in the order a newcomer needs them, and leave out dead ends and anything only you needed to learn. Four to six steps.

## Test-run it

After writing a guide, run it as the reader would before handing it over:

1. Open the guide file outside Instrument, in a browser of your own, where each button copies its words. In Instrument your clicks are not the reader's presses: a guide's buttons do nothing for them.
2. Press each step's button in order and send the words it copies in a real chat started fresh, as the reader's would be. Read each chat's result as it finishes; a step that waits on a person (a sign-in, a folder only they can open) is reported, not worked around.
3. For each step, record worked, didn't work, or needs a person, with a line on why.
4. Fix the guide where a step didn't work, and run the changed steps again.
5. Archive the test chats (`instrument chats archive <ids>`), and report the table.
<!-- prettier-ignore-end -->
