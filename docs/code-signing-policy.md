# Code signing policy

This policy covers the Windows installer of wazan (`wazan-setup-<version>.exe`), which is attached to the
[releases](https://github.com/moschle/wazan/releases) of this repository.

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).
(This line applies once the project has been admitted to the SignPath Foundation programme; until then the installer is unsigned.)

## What is signed

Only the installer built from this repository's own source by the workflow
[`.github/workflows/windows.yml`](../.github/workflows/windows.yml) on GitHub-hosted runners. The installer bundles
unmodified third-party open-source components, taken from their official releases at build time:
Python (Python Software Foundation License), MinGit from Git for Windows (GPL-2.0), the Python packages listed in
[`requirements.txt`](../requirements.txt) under their own open-source licences, and, as an optional component,
Tesseract OCR (Apache-2.0) with its trained data (Apache-2.0) and Poppler (GPL-2.0 or later) from conda-forge.

## Team roles

- Committers and reviewers: [Moritz Schlenstedt](https://github.com/moschle)
- Approvers: [Moritz Schlenstedt](https://github.com/moschle)

Changes by anyone else reach the repository only as pull requests reviewed by a committer. Every signing request
is approved by hand. All team members use multi-factor authentication for GitHub and SignPath.

## Privacy

This program will not transfer any information to other networked systems unless specifically requested by the user
or the person installing or operating it, with this exception: on start, wazan asks the GitHub API
(`api.github.com`) for the newest published release, sending no data about the user or the corpus;
this check can be switched off with `WAZAN_KEIN_UPDATE=1`. Poem texts never leave the computer. The research-access
functions (application, reports, own scans) send data to the project's server only when the user submits them in
the app; see the [data policy](../README.md#data-policy) for what is sent.

## Installation and removal

The installer installs for the current user only, needs no administrator rights, changes no system settings and
adds a Start menu entry (and, if chosen, a desktop icon). It can be removed under Settings, Apps; the corpus the user
added stays in the app folder.
