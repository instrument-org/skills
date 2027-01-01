// Guide kit: filled, unchanged, into the empty script at the end of a guide's
// body (the guide-page skill's SKILL.md has the command).
// Wires [data-step] sections: [data-start] writes the step's request, its
// <template data-prompt> words, into the box of the chat beside the guide for
// the reader to send; [data-done] marks a step done. One step is current, the
// first that is not done and not [data-optional]; [data-guide-end] shows once
// none is left. A step can offer choices, one [data-start][data-choice] button
// each with its own <template data-prompt="choice">; what is marked
// [data-path="step:choice"] shows while that choice is the one last sent, and
// [data-depends="step"] until one is. In Instrument it also offers Start over
// (in the top row once a step has progress, and in the end block) with an
// Undo, says when a guide left for over a day was last used, scrolls to the
// current step and lights it on load and when the guide comes back up, and
// keeps a bar naming the current step at the top once the head scrolls away,
// which offers a shared guide's link once every step is done.
// Each step's place is #step-<its data-step>, the id it gets unless it has one
// of its own; in Instrument a link to one scrolls to that step and lights it.
// Without Instrument, a [data-start] button copies the words.
(() => {
  const guide = window.instrument?.guide;
  const sections = [...document.querySelectorAll("[data-step]")];
  const ends = [...document.querySelectorAll("[data-guide-end]")];
  // A button's words: the template named for its choice, else the step's.
  const wordsOf = (section, button) => {
    const templates = [...section.querySelectorAll("template[data-prompt]")];
    const own =
      templates.find(
        (each) => each.dataset.prompt === (button.dataset.choice ?? ""),
      ) ?? templates[0];
    return (own?.content.textContent ?? "").trim();
  };
  // What a step's request is sent under: "Step 2 · Make the comparison".
  const titleOf = (section) => {
    if (section.dataset.title) {
      return section.dataset.title;
    }
    const heading = section.querySelector("h2")?.cloneNode(true);
    heading?.querySelector(".g-optional")?.remove();
    const name = heading?.textContent.replace(/\s+/g, " ").trim() ?? "";
    const number = section.querySelector(".g-num")?.textContent.trim();
    return [number && "Step " + number, name].filter(Boolean).join(" · ");
  };
  for (const button of document.querySelectorAll("[data-start], [data-done]")) {
    button.dataset.label = button.textContent.trim();
  }
  for (const section of sections) {
    section.dataset.stepTitle = titleOf(section);
    section.id ||= "step-" + section.dataset.step;
  }
  let steps = {};
  // The order a step's latest request was sent in, 0 before any was.
  const sentOf = (step) => steps[step]?.sentOrder ?? 0;
  // A step with choices the reader went back to with Try another, and the
  // order its latest request had then: it is open until another is sent.
  let reopened;
  // The choice of a step the reader is on: the one sent last, or none before
  // any was sent and after Try another.
  const pickOf = (step) => {
    if (reopened?.step === step && reopened.sentOrder === sentOf(step)) {
      return undefined;
    }
    const sent = Object.entries(steps[step]?.choices ?? {}).filter(
      ([, mark]) => mark.sentOrder !== undefined,
    );
    sent.sort(([, a], [, b]) => b.sentOrder - a.sentOrder);
    return sent[0]?.[0];
  };
  // Whether what is marked data-path="step:choice …" is on the reader's path.
  const isOnPath = (element) =>
    element.dataset.path
      .trim()
      .split(/\s+/)
      .some((each) => {
        const at = each.indexOf(":");
        return pickOf(each.slice(0, at)) === each.slice(at + 1);
      });
  // Where a step or a choice stands on the reader's path: one done before
  // the latest choice above it (`after`, that choice's order) is yet to do.
  const standing = (mark, after) => {
    const status = mark?.status ?? "not-started";
    return status === "done" && mark.sentOrder < after ? "not-started" : status;
  };
  const draw = () => {
    for (const element of document.querySelectorAll("[data-path]")) {
      element.hidden = !isOnPath(element);
    }
    for (const element of document.querySelectorAll("[data-depends]")) {
      element.hidden = pickOf(element.dataset.depends) !== undefined;
    }
    // Steps under a "depends on what you pick" line that is showing wait.
    let isLater = false;
    for (const each of document.querySelectorAll(
      "[data-step], [data-depends]",
    )) {
      if ("depends" in each.dataset) {
        isLater ||= !each.hidden;
      } else {
        each.toggleAttribute("data-later", isLater);
      }
    }
    let current;
    let after = 0;
    for (const section of sections) {
      if (section.hidden) {
        section.removeAttribute("data-current");
        continue;
      }
      const step = section.dataset.step;
      const status = standing(steps[step], after);
      const starts = [...section.querySelectorAll("[data-start]")];
      const hasChoices = starts.some((button) => "choice" in button.dataset);
      section.dataset.status = status;
      const isOpen =
        hasChoices && sentOf(step) > 0 && pickOf(step) === undefined;
      if (
        !current &&
        (status !== "done" || isOpen) &&
        !("optional" in section.dataset)
      ) {
        current = section;
      }
      const owns = starts.map((button) =>
        "choice" in button.dataset
          ? standing(steps[step]?.choices?.[button.dataset.choice], after)
          : status,
      );
      starts.forEach((button, at) => {
        const own = owns[at];
        const isChoice = "choice" in button.dataset;
        button.disabled = own === "working" || own === "waiting";
        button.toggleAttribute("data-unsent", own === "unsent");
        button.toggleAttribute("data-busy", isChoice && own === "working");
        button.toggleAttribute("data-made", own === "done");
        button.dataset.standing = own;
        button.textContent =
          own === "working" && !isChoice
            ? "Working…"
            : own === "stopped"
              ? "Try again"
              : own === "done"
                ? button.dataset.again || button.dataset.label + " again"
                : button.dataset.label;
      });
      for (const label of section.querySelectorAll("[data-status-text]")) {
        const isUnsent = owns.includes("unsent");
        label.toggleAttribute("data-unsent", isUnsent);
        label.textContent = isUnsent
          ? "Review and send in the chat"
          : owns.includes("waiting")
            ? "Answer in the chat"
            : "";
      }
      for (const button of section.querySelectorAll("[data-done]")) {
        button.textContent = status === "done" ? "Done" : button.dataset.label;
        button.setAttribute("aria-pressed", String(status === "done"));
      }
      if (hasChoices) {
        after = Math.max(after, sentOf(step));
      }
    }
    for (const section of sections) {
      section.toggleAttribute("data-current", section === current);
    }
    for (const end of ends) {
      end.hidden = current !== undefined;
    }
    if (guide) {
      drawLive(current);
    }
  };
  const take = (next) => {
    steps = next ?? {};
    draw();
  };
  // A press still being answered: a second one waits for it.
  const asking = new Set();
  for (const section of sections) {
    const step = section.dataset.step;
    for (const button of section.querySelectorAll("[data-start]")) {
      const label = button.textContent;
      button.addEventListener("click", async () => {
        const words = wordsOf(section, button);
        if (!guide) {
          try {
            await navigator.clipboard.writeText(words);
            button.textContent = "Copied";
          } catch {
            button.textContent = "Couldn’t copy";
          }
          setTimeout(() => (button.textContent = label), 1500);
          return;
        }
        if (asking.has(section)) {
          return;
        }
        asking.add(section);
        try {
          // A stopped step is asked again in its own chat.
          const continues =
            button.dataset.continues ??
            section.dataset.continues ??
            (button.dataset.standing === "stopped" && steps[step]?.chat
              ? step
              : undefined);
          await guide.start(step, words, {
            ...(button.dataset.choice ? { choice: button.dataset.choice } : {}),
            ...(continues ? { continues } : {}),
            title: section.dataset.stepTitle,
          });
          take(await guide.steps());
        } catch (error) {
          console.warn("guide: start failed", error);
        } finally {
          asking.delete(section);
        }
      });
    }
    for (const button of section.querySelectorAll("[data-done]")) {
      if (!guide) {
        button.hidden = true;
        continue;
      }
      button.addEventListener("click", () => {
        guide
          .check(step, section.dataset.status !== "done")
          .catch((error) => console.warn("guide: check failed", error));
      });
    }
  }
  if (!guide) {
    for (const button of document.querySelectorAll("[data-start]")) {
      button.textContent =
        "choice" in button.dataset
          ? button.dataset.label + ": copy prompt"
          : "Copy prompt";
    }
    // With no chat to follow, every path's steps show and nothing waits on a choice.
    for (const element of document.querySelectorAll("[data-depends]")) {
      element.hidden = true;
    }
    for (const button of document.querySelectorAll("[data-try-another]")) {
      button.hidden = true;
    }
    // Keeps the guide open where it is, in a browser or another app. In
    // Instrument a link opens beside the guide.
    for (const link of document.querySelectorAll('a[href]:not([href^="#"])')) {
      link.target = "_blank";
      link.rel = "noopener";
    }
    return;
  }
  // Try another goes back to a step's choices: nothing is sent, the step is
  // the one to do again, and the steps of the path just finished step aside.
  for (const button of document.querySelectorAll("[data-try-another]")) {
    button.addEventListener("click", () => {
      const step = button.dataset.tryAnother;
      reopened = { sentOrder: sentOf(step), step };
      draw();
      sections
        .find((section) => section.dataset.step === step)
        ?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }
  // In Instrument the page has the app's own chrome around it.
  document.documentElement.dataset.guideLive = "";
  const icon = (path) =>
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' +
    path +
    '"/></svg>';
  const RESET_ICON = icon("M4 4v5h5M4.6 13a7.5 7.5 0 1 0 1.9-6.6L4 9");
  const CLOCK_ICON = icon(
    "M12 7v5l3 2M4 4v5h5M4.6 13a7.5 7.5 0 1 0 1.9-6.6L4 9",
  );
  const resetButton = (className) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.innerHTML = RESET_ICON + "<span>Start over</span>";
    button.addEventListener("click", () =>
      startOver({ go: className === "g-reset-end" }),
    );
    return button;
  };
  // Whether any step has moved: sent, waiting in the box, or ticked.
  const hasProgress = () =>
    Object.values(steps).some(
      (mark) => mark?.status && mark.status !== "not-started",
    );
  // The numbered steps on the reader's path, and how many of them are done.
  const counted = () =>
    sections.filter(
      (section) => !section.hidden && section.querySelector(".g-num"),
    );
  const doneOf = () =>
    counted().filter((section) => section.dataset.status === "done").length;
  // The top row: the step count becomes "2 of 4 done" with Start over beside it.
  const top = document.querySelector(".g-top");
  const count =
    top?.querySelector("[data-guide-count]") ??
    [...(top?.children ?? [])].findLast((each) => each.tagName === "SPAN");
  const countText = count?.textContent ?? "";
  const topReset = resetButton("g-reset");
  topReset.hidden = true;
  if (count) {
    const progress = document.createElement("span");
    progress.className = "g-top-progress";
    count.replaceWith(progress);
    progress.append(count, topReset);
  }
  // The end block offers Start over too.
  for (const end of ends) {
    const body = end.querySelector(".g-end-body") ?? end;
    let actions = body.querySelector(".g-actions");
    if (!actions) {
      actions = document.createElement("p");
      actions.className = "g-actions";
      body.append(actions);
    }
    actions.append(resetButton("g-reset-end"));
  }
  // The undo line, at the foot of the window while a cleared guide can be put back.
  const toast = document.createElement("div");
  toast.className = "g-toast";
  toast.setAttribute("role", "status");
  toast.hidden = true;
  toast.innerHTML = '<span></span><button type="button">Undo</button>';
  document.body.append(toast);
  let toastTimer;
  const say = (words, { undo = false, ms = 8000 } = {}) => {
    toast.querySelector("span").textContent = words;
    toast.querySelector("button").hidden = !undo;
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toast.hidden = true), ms);
  };
  toast.querySelector("button").addEventListener("click", async () => {
    toast.hidden = true;
    try {
      const back = await guide.restore();
      if (back) {
        take(back);
        goToCurrent({ force: true });
      } else {
        say("Couldn’t undo", { ms: 3000 });
      }
    } catch (error) {
      console.warn("guide: undo failed", error);
    }
  });
  // From the end block the guide goes back up to step 1; from the top it stays put.
  async function startOver({ go = false } = {}) {
    try {
      const next = await guide.reset();
      if (!next) {
        return;
      }
      reopened = undefined;
      returnLine.hidden = true;
      take(next);
      say("Guide progress cleared", { undo: true });
      if (go) {
        goToCurrent({ force: true });
      }
    } catch (error) {
      console.warn("guide: start over failed", error);
    }
  }
  // "Last used Dec 7 · 2 of 4 done", under the title of a guide whose
  // progress last moved over a day ago, with Start over and Continue.
  const DAY_MS = 24 * 60 * 60 * 1000;
  const returnLine = document.createElement("div");
  returnLine.className = "g-return";
  returnLine.hidden = true;
  returnLine.innerHTML =
    '<span class="g-return-mark">' +
    CLOCK_ICON +
    '</span><p><b></b><span></span></p><span class="g-return-actions"></span>';
  const continueButton = document.createElement("button");
  continueButton.type = "button";
  continueButton.className = "primary";
  continueButton.textContent = "Continue";
  continueButton.addEventListener("click", () => {
    returnLine.hidden = true;
    draw();
    goToCurrent({ force: true });
  });
  const returnReset = document.createElement("button");
  returnReset.type = "button";
  returnReset.textContent = "Start over";
  returnReset.addEventListener("click", () => startOver());
  returnLine
    .querySelector(".g-return-actions")
    .append(returnReset, continueButton);
  document.querySelector(".g-head h1")?.after(returnLine);
  const dayOf = (at) => {
    const date = new Date(at);
    return date.toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
      ...(date.getFullYear() === new Date().getFullYear()
        ? {}
        : { year: "numeric" }),
    });
  };
  // A press on a step's button is the reader going on, so the line goes.
  document.addEventListener("click", (event) => {
    if (event.target.closest?.("[data-start], [data-done]")) {
      returnLine.hidden = true;
      toast.hidden = true;
      draw();
    }
  });
  // The bar at the top: the current step's number, name, state and buttons,
  // shown once the head has scrolled away.
  const bar = document.createElement("div");
  bar.className = "g-here";
  bar.hidden = true;
  bar.innerHTML =
    '<div class="g-here-in"><span class="g-num"></span><button type="button" class="g-here-name"><small></small><b></b></button><span class="g-actions"></span></div>';
  document.body.append(bar);
  let headInView = true;
  const head = document.querySelector(".g-head");
  if (head && "IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      headInView = entry.isIntersecting;
      bar.hidden = headInView || !bar.dataset.hereStep;
    }).observe(head);
  }
  bar.querySelector(".g-here-name").addEventListener("click", () => {
    goToCurrent({ force: true });
  });
  // Where the guide was opened from, which Instrument writes at the end of
  // the copy it keeps of a shared guide; none for a guide made here.
  const sharedAt = () =>
    [...document.querySelectorAll('meta[name="instrument-page-address"]')].at(
      -1,
    )?.content;
  const share = document.createElement("button");
  share.type = "button";
  share.textContent = "Share guide";
  share.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(sharedAt());
      share.textContent = "Link copied";
    } catch {
      share.textContent = "Couldn’t copy";
    }
    setTimeout(() => (share.textContent = "Share guide"), 1500);
  });
  const drawBar = (current) => {
    if (!current) {
      // Every step is done: the bar says so and offers a shared guide's link.
      const isShared = sharedAt() !== undefined;
      bar.dataset.hereStep = isShared ? "end" : "";
      bar.hidden = headInView || !isShared;
      bar.dataset.status = "done";
      bar.toggleAttribute("data-current", false);
      bar.querySelector(".g-num").textContent = "";
      bar.querySelector("small").textContent = "";
      const total = counted().length;
      bar.querySelector("b").textContent =
        total === 1 ? "Step done" : "All " + total + " steps done";
      bar.querySelector(".g-actions").replaceChildren(share);
      return;
    }
    const all = counted();
    const number = current.querySelector(".g-num")?.textContent.trim() ?? "";
    bar.dataset.hereStep = current.dataset.step;
    bar.dataset.status = current.dataset.status;
    bar.toggleAttribute("data-current", true);
    bar.querySelector(".g-num").textContent = number;
    bar.querySelector("small").textContent = number
      ? "Step " + number + " of " + all.length
      : "";
    const heading = current.querySelector("h2")?.cloneNode(true);
    heading?.querySelector(".g-optional")?.remove();
    bar.querySelector("b").textContent =
      heading?.textContent.replace(/\s+/g, " ").trim() ?? "";
    const actions = bar.querySelector(".g-actions");
    actions.replaceChildren();
    // A choice waiting in the box is the one the bar keeps.
    const waiting = current.querySelector(
      ".g-actions [data-start][data-unsent]",
    );
    for (const original of current.querySelectorAll(
      ".g-actions [data-start], .g-actions [data-done], .g-actions [data-status-text]",
    )) {
      if (
        waiting &&
        original !== waiting &&
        original.matches("[data-start][data-choice]")
      ) {
        continue;
      }
      const copy = original.cloneNode(true);
      if (copy.tagName === "BUTTON") {
        copy.addEventListener("click", () => original.click());
      }
      actions.append(copy);
    }
    bar.hidden = headInView;
  };
  // Where the reader is: the page is never moved while they scroll it.
  const QUIET_MS = 4000;
  let readAt = 0;
  let movingUntil = 0;
  addEventListener(
    "scroll",
    () => {
      if (Date.now() > movingUntil) {
        readAt = Date.now();
      }
    },
    { passive: true },
  );
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let litTimer;
  // Scrolls so the current step is in view, below the done step before it
  // where both fit, and lights it a moment.
  function goToCurrent({ force = false } = {}) {
    const current = sections.find((section) => "current" in section.dataset);
    if (!current || (!force && Date.now() - readAt < QUIET_MS)) {
      return;
    }
    shownStep = current.dataset.step;
    goTo(current);
  }
  // The step a #step-<id> address names, when it shows.
  const stepOfHash = () => {
    const named = /^#step-(.+)$/.exec(location.hash)?.[1];
    if (!named) {
      return undefined;
    }
    let step;
    try {
      step = decodeURIComponent(named);
    } catch {
      return undefined;
    }
    return sections.find(
      (section) => section.dataset.step === step && !section.hidden,
    );
  };
  // A link to a step goes there and lights it, and the page then stays where
  // the reader is until the current step moves on.
  function goToLinked() {
    const linked = stepOfHash();
    if (!linked) {
      return false;
    }
    returnLine.hidden = true;
    draw();
    shownStep = sections.find((section) => "current" in section.dataset)
      ?.dataset.step;
    readAt = Date.now();
    goTo(linked);
    return true;
  }
  addEventListener("hashchange", () => {
    requestAnimationFrame(goToLinked);
  });
  function goTo(current) {
    const room = (bar.offsetHeight || 56) + 16;
    // A place heading right above the step goes with it.
    const place = current.previousElementSibling?.matches(".g-place")
      ? current.previousElementSibling
      : current;
    const box = current.getBoundingClientRect();
    const start = place.getBoundingClientRect().top;
    const before = sections
      .slice(0, sections.indexOf(current))
      .findLast((section) => !section.hidden);
    const above = before?.getBoundingClientRect();
    const inView = start >= room && box.bottom <= innerHeight;
    if (!inView) {
      const to =
        above && box.bottom - above.top + room < innerHeight
          ? Math.min(above.top, start)
          : start;
      movingUntil = Date.now() + 1200;
      scrollTo({
        behavior: reduced.matches ? "auto" : "smooth",
        top: scrollY + to - room,
      });
    }
    for (const section of sections) {
      section.removeAttribute("data-lit");
    }
    current.toggleAttribute("data-lit", true);
    clearTimeout(litTimer);
    litTimer = setTimeout(() => current.removeAttribute("data-lit"), 2600);
  }
  // The current step the reader last had in view, so a guide brought back
  // up after its step moved on goes to the new one.
  let shownStep;
  function drawLive(current) {
    const moved = hasProgress();
    // While the Last used line asks, the top row stays as the guide wrote it.
    const asking = !returnLine.hidden;
    if (count) {
      count.textContent =
        moved && !asking
          ? doneOf() + " of " + counted().length + " done"
          : countText;
    }
    topReset.hidden = !moved || asking;
    drawBar(current);
    if (!returnLine.hidden) {
      returnLine.querySelector("p span").textContent =
        " · " + doneOf() + " of " + counted().length + " done";
    }
  }
  const comeBack = () => {
    const current = sections.find((section) => "current" in section.dataset);
    if (current && hasProgress() && current.dataset.step !== shownStep) {
      goToCurrent();
    }
  };
  const leave = () => {
    shownStep = sections.find((section) => "current" in section.dataset)
      ?.dataset.step;
  };
  // A guide in a tab put behind another stays visible to the page and only
  // loses focus, so focus counts as coming back too, except focus a press in
  // the page brings, which the page must not move under.
  let pressedAt = 0;
  addEventListener("pointerdown", () => (pressedAt = Date.now()), true);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      comeBack();
    } else {
      leave();
    }
  });
  addEventListener("blur", leave);
  addEventListener("focus", () => {
    if (Date.now() - pressedAt > 500) {
      comeBack();
    }
  });
  addEventListener("pageshow", comeBack);
  draw();
  guide.on("steps", take);
  Promise.all([guide.steps(), guide.changedAt?.().catch(() => null)]).then(
    ([first, changedAt]) => {
      take(first);
      if (stepOfHash()) {
        requestAnimationFrame(goToLinked);
        return;
      }
      const current = sections.find((section) => "current" in section.dataset);
      if (!hasProgress() || !current) {
        shownStep = current?.dataset.step;
        return;
      }
      if (typeof changedAt === "number" && Date.now() - changedAt > DAY_MS) {
        returnLine.querySelector("b").textContent =
          "Last used " + dayOf(changedAt);
        returnLine.hidden = false;
        drawLive(current);
        shownStep = current.dataset.step;
        return;
      }
      // Laid out first, so the step is measured where it shows.
      requestAnimationFrame(() => goToCurrent());
    },
    () => {},
  );
})();

// Files the guide comes with: lists each <script data-guide-file> block in the
// foot's [data-files] part, and shows one when its row is pressed.
(() => {
  const blocks = [...document.querySelectorAll("script[data-guide-file]")];
  const list = document.querySelector("[data-files]");
  if (!blocks.length || !list) {
    return;
  }
  const viewer = document.createElement("dialog");
  viewer.className = "g-viewer";
  viewer.setAttribute("aria-label", "A file this guide comes with");
  viewer.innerHTML =
    '<div class="g-viewer-in"><div class="g-viewer-bar"><b></b><span></span><button data-viewer-copy>Copy</button><button data-viewer-close>Close</button></div><div class="g-code"></div></div>';
  document.body.append(viewer);
  const code = viewer.querySelector(".g-code");
  const unpack = async (block) => {
    const bytes = Uint8Array.from(
      atob(block.textContent.replace(/\s+/g, "")),
      (c) => c.charCodeAt(0),
    );
    if (block.dataset.encoding !== "gzip-base64") {
      return bytes;
    }
    const stream = new Blob([bytes])
      .stream()
      .pipeThrough(new DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  };
  const isText = (bytes) => !bytes.subarray(0, 4096).includes(0);
  const size = (n) =>
    n < 1000
      ? n + " bytes"
      : n < 1e6
        ? Math.round(n / 1000) + " KB"
        : (n / 1e6).toFixed(1) + " MB";
  const lines = (bytes) =>
    bytes.reduce((n, byte) => n + (byte === 10), 1).toLocaleString() + " lines";
  const show = async (block) => {
    const bytes = await unpack(block);
    const text = isText(bytes);
    viewer.querySelector("b").textContent = block.dataset.guideFile;
    viewer.querySelector("span").textContent = [
      block.dataset.about,
      text && lines(bytes),
      size(bytes.length),
    ]
      .filter(Boolean)
      .join(" · ");
    code.textContent = text
      ? new TextDecoder().decode(bytes)
      : "This file is not text.";
    viewer.querySelector("[data-viewer-copy]").hidden = !text;
    viewer.showModal();
    code.scrollTop = 0;
  };
  for (const block of blocks) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.className = "g-file";
    button.innerHTML =
      '<span class="g-file-name"></span><span class="g-file-about"></span><span class="g-file-facts"></span><span class="g-file-view">View</span>';
    button.querySelector(".g-file-name").textContent = block.dataset.guideFile;
    button.querySelector(".g-file-about").textContent =
      block.dataset.about ?? "";
    button.addEventListener("click", () => show(block));
    unpack(block).then(
      (bytes) => {
        button.querySelector(".g-file-facts").textContent =
          (isText(bytes) ? lines(bytes) + " · " : "") + size(bytes.length);
      },
      () => {},
    );
    item.append(button);
    list.querySelector("ul").append(item);
  }
  list.hidden = false;
  viewer
    .querySelector("[data-viewer-close]")
    .addEventListener("click", () => viewer.close());
  viewer.addEventListener(
    "click",
    (event) => event.target === viewer && viewer.close(),
  );
  viewer
    .querySelector("[data-viewer-copy]")
    .addEventListener("click", async (event) => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        event.target.textContent = "Copied";
      } catch {
        event.target.textContent = "Couldn’t copy";
      }
      setTimeout(() => (event.target.textContent = "Copy"), 1500);
    });
})();
