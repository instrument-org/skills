// The week a Python release has to be out before a skill locks it, as pnpm's
// `minimumReleaseAge` holds npm packages. The app installs what a skill's
// uv.lock names without asking its age again, so a release is held here or
// nowhere.
//
// uv's own `exclude-newer` in pyproject.toml would do this, but it is also
// written to the lockfile's `[options]`, and the app runs uv with no project
// config, which then refuses the lockfile as out of date.

const RELEASE_AGE_DAYS = 7;
const DAY_MS = 24 * 60 * 60 * 1000;

/** The moment a release has to be out before to be locked at `now`. */
export function lockCutoff(now: Date): Date {
  return new Date(now.getTime() - RELEASE_AGE_DAYS * DAY_MS);
}

/** The lockfile without the cutoff it was resolved with, which leaves every version as it is. */
export function withoutLockOptions(lock: string): string {
  return lock.replace(/^\[options\]\n(?:.+\n)*\n?/m, "");
}

/** What in a uv.lock is too new to ship, or can't be told, one line a package. */
export function lockProblems(lock: string, now: Date): string[] {
  const cutoff = lockCutoff(now);
  return lock
    .split(/^\[\[package\]\]$/m)
    .slice(1)
    .flatMap((entry) => {
      const name = /^name = "(.+)"$/m.exec(entry)?.[1];
      const version = /^version = "(.+)"$/m.exec(entry)?.[1];
      const files = entry.match(/\{ url = "[^}]*\}/g) ?? [];
      const uploads = files.map(
        (file) => /upload-time = "([^"]+)"/.exec(file)?.[1],
      );
      if (uploads.includes(undefined)) {
        return [`uv.lock doesn't say when ${name} ${version} was published`];
      }
      return uploads.some((at) => at !== undefined && new Date(at) > cutoff)
        ? [
            `uv.lock has ${name} ${version}, published less than ${RELEASE_AGE_DAYS} days ago`,
          ]
        : [];
    });
}
