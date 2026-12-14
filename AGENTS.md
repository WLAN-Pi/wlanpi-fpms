# Guidance for coding agents

Follow the org-wide agent guidance in [WLAN-Pi/developers](https://github.com/WLAN-Pi/developers/blob/main/agents/AGENTS.md).

wlanpi-fpms is the front panel menu system for the WLAN Pi: the menu on the
display, driven by the front panel buttons. The Python package is `fpms`;
tests are in `tests`. The repo ships as a Debian package built with
dh-virtualenv.

## Every change

- Comments explain why, not what. Keep a comment only for what the code
  cannot show: an outside constraint with its source, a `TODO` with an issue
  link, or a `ponytail:` note. No commented-out code, banners or change
  narration. The `comment lint` CI job checks added lines with
  `comment_lint.py` from WLAN-Pi/developers; `comment-ok: <reason>` on a line
  allows a real exception.
- Prove it works: nothing is done until it is verified. Fill in the
  "How it was verified" section of the PR template with the commands you
  ran, what they showed, and what you did not run.
- Subtract before you add: remove first, then build. Delete the dead code,
  unused dependencies and stale docs that a change makes obsolete before
  adding new ones.
- Document architectural decisions that are consequential or difficult to
  infer from the code. Explain why they were made, what constraints they
  impose and when relevant, their trade-offs. Remove obsolete decisions.

## Lint and test

CI runs these through tox on Python 3.13:

- `tox -e lint`: `ruff check fpms tests`, then `mypy fpms`
- `tox -e formatcheck`: `ruff format --check fpms tests`
- `tox -e py313`: the pytest suite

`tox -e format` rewrites the tree with `ruff format`.

## Branch and PR rules

- PRs target `main`. Follow the
  [developer guide](https://github.com/WLAN-Pi/developers/blob/main/CONTRIBUTING.md).
- Only a release pull request edits `debian/changelog` or
  `fpms/__version__.py`. Follow
  [Land a Fix and Cut a Release](https://github.com/WLAN-Pi/developers/blob/main/RELEASING.md).
