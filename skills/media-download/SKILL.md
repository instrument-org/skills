---
name: media-download
description: "Download video, audio, captions, and metadata from web links with yt-dlp. Use when a task needs media from a URL, such as YouTube or a podcast, on disk."
compatibility: 'Outside Instrument: needs yt-dlp, ffmpeg and Node 22 or newer on PATH. Install yt-dlp with `pip install -U "yt-dlp[default,curl-cffi]"`, or put `uvx "yt-dlp[default,curl-cffi]@latest"` in place of `yt-dlp`. For a page that needs a sign-in, `--cookies-from-browser <browser>` works there.'
---

# Media Download

Use `yt-dlp` directly. It handles thousands of sites, plain direct links, and HLS or DASH streams behind a single interface, so treat the command line as the composition surface rather than looking for a wrapper.

Downloading is rarely the goal. It is the first step of a transcript, a clip, a summary, or an edit. Decide what the user actually wants before choosing flags, because the cheapest correct path is often not a download at all.

Read [references/recipes.md](references/recipes.md) for metadata, thumbnails, chapters, subtitle language selection, playlists, format-sort depth, live streams, and rate limiting.

## Keep yt-dlp current

Sites change their delivery constantly, so a stale copy is the single most common cause of failure.

**Install it with this, and run it again when extraction fails, before debugging the command:**

```bash
pip install -U "yt-dlp[default,curl-cffi]"
```

Only releases at least a week old install here, so when an updated copy still fails on something that plays in the browser, the fix may be too new: say so instead of retrying.

**On YouTube, add `--js-runtimes node` to every command.** Without it yt-dlp cannot solve the site's JavaScript challenges and finds fewer formats.

## Choose an approach

| The user wants                                    | Do this                                               |
| ------------------------------------------------- | ----------------------------------------------------- |
| A transcript or "what does this say"              | Try published captions first, then fall back to audio |
| The video file itself                             | Download with an explicit format preset               |
| Just the audio, or a podcast                      | Extract audio only, skipping video download entirely  |
| A specific moment or clip                         | Download only that section, not the whole file        |
| Title, duration, chapters, thumbnail              | Print metadata without downloading                    |
| A direct link to a plain `.mp4`, `.pdf`, or image | Fetch it normally; yt-dlp is not required             |

## Workflow

1. Inspect the URL before committing to a download.
2. Choose the smallest artifact that satisfies the request.
3. Download into the job's folder with `-P "<job>"`, which yt-dlp creates.
4. Verify the output before reporting success.
5. Hand off to the `ffmpeg` or `local-ml` skill for anything beyond acquisition.

## Inspect first

Never start a large download blind. Print what is behind the URL:

```bash
yt-dlp --print "%(title)s | %(duration)s s | %(filesize,filesize_approx)s bytes" "$URL"
```

Use the comma fallback in `%(filesize,filesize_approx)s`. Many extractors leave `filesize` empty on one field but not the other, and a bare `%(filesize_approx)s` reports `NA` on sources that do report an exact size.

Full metadata as JSON, still without downloading:

```bash
yt-dlp --skip-download --write-info-json -P "<job>" -o "%(id)s" "$URL"
```

List what is actually on offer:

```bash
yt-dlp --list-formats "$URL"
yt-dlp --list-subs "$URL"
```

Tell the user the duration and approximate size before starting anything long or large. They may only want a section.

## Captions before transcription

For any transcript request, check for published captions first. They are a small text download, they are already speaker-timed, and they cost no inference. Local transcription costs a model download and minutes of CPU per hour of audio.

Ask for the human-written ones, in the recording's language:

```bash
yt-dlp --skip-download --write-subs --sub-langs "en.*" --convert-subs srt \
  -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

When that writes no file (it still exits 0), ask for the automatic ones:

```bash
yt-dlp --skip-download --write-auto-subs --sub-langs en --convert-subs srt \
  -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

Name the language exactly in the second: a pattern, or a language the recording is not in, asks YouTube for machine translations, which it refuses with HTTP 429.

Only when `--list-subs` reports no usable track should you fall back to downloading audio and transcribing it. Say which route you took, because auto-generated captions and local transcription have different error profiles, and neither is a verbatim record.

Auto-generated caption files often repeat lines as the rolling display updates. Deduplicate before presenting a transcript.

## Audio for transcription

When captions are unavailable, extract audio in the form the transcriber wants rather than downloading a video and converting it afterwards.

The `local-ml` skill's speech-to-text expects mono 16 kHz audio. Produce it in one step:

```bash
yt-dlp -x --audio-format wav \
  --postprocessor-args "ExtractAudio:-ar 16000 -ac 1" \
  -P "<job>" -o "audio.%(ext)s" "$URL"
```

`-x` discards the video stream, so this downloads far less than a full video on most sources. For a listenable file rather than a transcription input, use the `mp3` preset instead:

```bash
yt-dlp -t mp3 -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

Warn about cost before transcribing a long recording. State the duration, and note that the first local transcription downloads model weights.

## Video

Use the built-in presets rather than hand-writing format selectors. `-t mp4` requests a broadly compatible H.264 and AAC result and remuxes it into MP4:

```bash
yt-dlp -t mp4 -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

Cap resolution when full quality is not needed. This avoids pulling a 4K source for a file that will be watched in a window:

```bash
yt-dlp -t mp4 -S "res:1080" -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

Order matters here. Each `-S` is prepended to the accumulated sort, so the last one on the command line has the highest priority. `-t mp4 -S "res:1080"` caps resolution, while `-S "res:1080" -t mp4` does not, because the preset's own sort then outranks it and picks the highest resolution available.

Prefer `-S` sorting over an explicit `-f` selector string. Sorting degrades gracefully when the requested combination is unavailable, whereas a strict `-f` expression fails outright on sources that do not offer that exact pairing.

Merging separate video and audio streams requires ffmpeg. So do audio extraction, remuxing, and section downloads.

## Sections and clips

Download only the part the user asked about instead of fetching hours to keep one minute:

```bash
yt-dlp --download-sections "*3:20-5:00" -t mp4 -P "<job>" -o "clip.%(ext)s" "$URL"
```

The `*` prefix marks a time range. Without it the argument is a regular expression matched against chapter titles, which is the better choice when the user names a chapter rather than a timestamp.

Cuts land on keyframes, so the result usually runs slightly longer than the range requested. Add `--force-keyframes-at-cuts` when the boundaries must be exact, accepting a re-encode. Verify the actual duration afterwards rather than assuming it matches the request.

## Output paths and filenames

Give every download an explicit template. Media titles routinely contain slashes, colons, emoji, and right-to-left text, all of which break on at least one supported platform:

```bash
yt-dlp --restrict-filenames -P "<job>" -o "%(title)s.%(ext)s" "$URL"
```

`--restrict-filenames` reduces names to ASCII without spaces or `&`. Use it whenever the filename will be passed to another command, and prefer a caller-chosen fixed name when the file is an intermediate that only this task will read.

Quote the URL. Query strings contain `&`, which otherwise backgrounds the command in most shells.

## Playlists

A playlist or channel URL can expand to thousands of items. yt-dlp follows that expansion by default when the URL is a playlist.

Default to a single video, and require an explicit request before fetching a whole list:

```bash
yt-dlp --no-playlist "$URL"          # URL is a video that also sits in a playlist
yt-dlp -I 1:5 "$PLAYLIST_URL"        # first five items only
```

Before downloading a playlist, print its length and tell the user. Confirm before starting anything that will run long or consume significant disk.

## When access fails

| Symptom                                      | Try                                                            |
| -------------------------------------------- | -------------------------------------------------------------- |
| Unable to extract, or a format that vanished | Update yt-dlp; this is the most likely cause                   |
| Sign-in required, or age restriction         | The in-app browser, below                                      |
| Blocked as a bot, or a challenge page        | `--impersonate chrome`                                         |
| HTTP 429, or throttling partway through      | `--limit-rate 1M --sleep-requests 1`, or the `-t sleep` preset |
| Fragment errors on a long stream             | Rerun the same command; yt-dlp resumes rather than restarting  |

`--cookies-from-browser` fails here: the profiles of the user's browsers are closed to commands. When a page needs a sign-in, open it with `agent-browser`, have the user sign in there, and start the media playing. Its address is in `agent-browser network requests --type media`, or `--filter m3u8` for a stream (reload the page when it lists nothing), and yt-dlp takes it like any other link:

```bash
yt-dlp --add-header "Referer:<the page>" -P "<job>" -o "talk.%(ext)s" "<the media address>"
```

When the site refuses that address too, tell the user the media cannot be downloaded.

Ask the user before using their sign-in or impersonation. A sign-in wall is often a signal that the content is not meant to be fetched this way.

## Scope

- Download only what the user asked for. Do not opportunistically archive a channel because a URL happened to point into one.
- Do not attempt to defeat DRM, paywalls, or access controls. If a source is protected, say so and stop.
- Downloaded media belongs to someone. Do not redistribute it, and note the source URL when producing a derived artifact.
- Treat `--write-info-json` output as potentially personal. It can carry uploader details and comments.

## Verify

Confirm the file is real media and matches the request:

```bash
ffprobe -v error -show_format -show_streams -of json "$OUTPUT"
```

Check what the request actually depended on:

- Duration matches, especially after a section download.
- The expected streams exist. An audio-only extraction should have no video stream, and a video download should have audio unless the source had none.
- Sample rate and channel count are right when the file feeds a transcriber.
- The file is not a few kilobytes of HTML error page wearing a media extension.

A nonzero exit code from yt-dlp means the download failed even if a `.part` file remains. Do not treat leftover fragments as success.

## Hand off

Acquisition ends here. For anything further:

- Trimming, converting, resizing, concatenating, extracting frames, or normalizing audio: the `ffmpeg` skill.
- Transcribing audio with no published captions: the `local-ml` skill.
- Pages that are not media, or media only reachable after interaction: `agent-browser`.

Downloading a file and re-encoding it in the same breath usually means the download flags were wrong. Prefer getting the right artifact from yt-dlp over fixing it afterwards.

## Common failures

| Symptom                                        | Likely fix                                                        |
| ---------------------------------------------- | ----------------------------------------------------------------- |
| `Unsupported URL` on a site that clearly works | Update yt-dlp                                                     |
| Requested format is not available              | Use `-S` sorting instead of a strict `-f` selector                |
| Output has video when only audio was wanted    | Add `-x`, and confirm with ffprobe                                |
| Merged output fails, or stays as two files     | ffmpeg is missing or not on PATH                                  |
| Subtitles download but are empty               | The track was auto-generated and unavailable; check `--list-subs` |
