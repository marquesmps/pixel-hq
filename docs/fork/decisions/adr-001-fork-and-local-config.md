# ADR-001: Customise Pixel HQ in a fork; keep personal settings out of the repo

**Status:** Accepted

## Context

Pixel HQ is a Herdr layout: a set of mods that a person copies into `~/.config/herdr-app/`. Herdr mods cannot extend each other: a new mod cannot draw inside another mod's block. So changes to the desks or pane headers, such as PHQ-001's skill badge, mean editing `company-agents` and `company-pane` themselves.

Pixel HQ's **Update now** button downloads release files from `bnhan2710/pixel-hq` (`REPO_API` / `REPO_RAW` in `mods/company-agents/updater.js`) and overwrites any installed file that changed upstream. Local edits made in the installed folder would be lost.

This repository is public.

## Decision

1. **Work in this fork.** `origin` is the fork and `upstream` is `bnhan2710/pixel-hq`. Changes are made on branches and merged here. Upstream releases come in through `git merge upstream/main`. Changes that are useful to everyone are offered upstream as pull requests.
2. **Fork-only documents** (stories, decisions) live under `docs/fork/`, so that an upstream PR can leave them out.
3. **Personal settings stay out of the repo.** Anything specific to one person's setup lives in local files in the Herdr config folder, next to the existing `pixel-hq-names.json`: skill names, persona labels and colours, paths, machine names. The repo ships only generic examples.
4. **Install from the fork, not with Update now.** Until the updater can point at the fork, installed copies are updated by copying this fork's files into the Herdr config folder, and **Update now** is not used.

## Consequences

- Upstream changes need a merge, and conflicts in `company-agents` or `company-pane` are possible. Keeping edits small and isolated (new helpers, few touch points) keeps that cheap.
- The update badge in the status bar will still offer upstream releases; it has to be ignored until the updater is changed. That change is a separate decision.
