# Build the link by hand

Only when `open-in-instrument-link.ts` can't run. The line is `**<title>** · \`<path>\` · [Open in Instrument](link)`, the link's words always exactly `Open in Instrument`. Use these website forms, which work whether or not the app is installed; never write `instrument://` by hand, which reads other names and opens nothing.

- One output: `https://instrument.work/open#` and then the absolute path with forward slashes, or under the home folder `~/` and the rest, each segment encoded with `encodeURIComponent`, plus `(` `)` `'` `!` `*` as `%28` `%29` `%27` `%21` `%2A` so the Markdown link holds. A space is `%20`, `#` is `%23`, `+` is `%2B`, `%` is `%25`. On Windows the drive leads: `/C:/Users/Sam/report.pdf`. A folder ends with `/`.
- Several: `https://instrument.work/open#title=<work>&from=<you>&group=<tab group>&f=<path>&f=<path>`, each value encoded whole the same way (so `/` is `%2F`), the paths in the order you list them under the line. One output with a group takes this form too, with one `f`. `left=` and `right=` in place of `f=` put a tab on that side, and take a web page's URL as well as a path.
- A new chat: `https://instrument.work/open#new?text=<words>`, the words encoded whole the same way.
