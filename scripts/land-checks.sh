#!/usr/bin/env bash
# The checks agent-hooks' land.sh runs on what a landing changes, from the top
# of the worktree being landed:
#
#   scripts/land-checks.sh preview <target>  # printed before queuing; nothing here yet
#   scripts/land-checks.sh all <target>      # what CI would fail on for the change
#   scripts/land-checks.sh types <target>    # the types alone, after an unrelated move
#   scripts/land-checks.sh moved <target> <file>...
#                                            # after the target moved and changed these
#                                            # files the change changes too
#   scripts/land-checks.sh modes             # the modes above, for land.sh to ask
#
# What is checked is `git diff <target>...HEAD`, so a batch of branches is
# checked as one change: the CI tasks of each skill, template, block or tool it
# touches and of what depends on one, the root's types when it touches a script,
# the scripts tests when it touches a script or a skill, and the repo-wide checks
# that take seconds. `moved` runs the per-path checks for the given files alone.
# Exits nonzero on the first failing step.
set -euo pipefail

mode=${1:-}
target=${2:-}
if [[ "$mode" == modes ]]; then
  echo "preview all types moved"
  exit 0
fi
[[ -n "$target" ]] || { echo "usage: scripts/land-checks.sh preview|all|types <target> | moved <target> <file>..." >&2; exit 1; }
case "$mode" in
  preview)
    # A red main hides the next failure behind it, so every landing says so.
    status=$(gh run list --branch main --workflow CI --limit 1 --json conclusion,headSha -q '.[0] | .conclusion + " " + .headSha[0:7]' 2>/dev/null || true)
    [[ "$status" == failure* ]] && echo "land: CI is red on main at ${status#* }; gh run list --branch main" >&2
    exit 0 ;;
  all | moved) tasks=(check:types check:skill check:python test) ;;
  types) tasks=(check:types) ;;
  *) echo "land: unknown check $mode; preview, all, types or moved" >&2; exit 1 ;;
esac

if [[ "$mode" == moved ]]; then
  changed=$(printf '%s\n' "${@:3}" | sed '/^$/d' | sort -u)
else
  changed=$(git diff --name-only "$target"...HEAD)
fi

# CI installs over an installed tree with CI's strict settings, which fail on
# things a local install only warns about, such as a dependency's build that
# allowBuilds neither allows nor denies. The worktree is installed already, so
# this is that repeat install.
if [[ "$mode" == all ]] && grep -qE '(^|/)(package\.json|pnpm-lock\.yaml)$|^pnpm-workspace\.yaml$|^\.npmrc$' <<< "$changed"; then
  CI=true pnpm install --frozen-lockfile
fi

filters=()
while read -r dir; do
  # A folder the change deletes has nothing left to run, and turbo refuses it.
  [[ -d "$dir" ]] && filters+=("--filter=...{./$dir}")
done < <(grep -oE '^(skills|templates|blocks|tools)/[^/]+' <<< "$changed" | sort -u || true)
root=()
if grep -qE '^[^/]+\.(ts|mts|mjs)$|^scripts/.*\.ts$|^tsconfig[^/]*\.json$|^package\.json$' <<< "$changed"; then
  root+=(//#check:types)
  [[ "$mode" != types ]] && root+=(//#test:scripts)
elif [[ "$mode" != types ]] && grep -q '^skills/' <<< "$changed"; then
  # The scripts tests read skills' files and start every skill's scripts.
  root+=(//#test:scripts)
fi
if [[ "$mode" == all ]]; then
  root+=(//#check:skills //#check:gitignore //#check:unused //#check:syncpack //#check:page-skill //#check:python //#check:python-wheels)
  grep -q '^\.github/' <<< "$changed" && root+=(//#check:actions)
  # Each skill is checked by these, so a change to one can fail any skill.
  if grep -qE '^scripts/(check-skill|generate-skill-md|python-[a-z]+)\.ts$' <<< "$changed"; then
    root+=(check:skill)
  fi
fi

if ((${#filters[@]} > 0)); then
  pnpm exec turbo run "${tasks[@]}" "${filters[@]}" --continue=dependencies-successful --output-logs errors-only
fi
if ((${#root[@]} > 0)); then
  pnpm exec turbo run "${root[@]}" --continue=dependencies-successful --output-logs errors-only
fi
