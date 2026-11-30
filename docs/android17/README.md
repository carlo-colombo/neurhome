# Android 17 developer guide (local copy)

Text-only snapshots of the official Android 17 (API 37) developer documentation,
fetched on 2026-11-30 from `developer.android.com`. Kept in the repo so the
behaviour-change list can be reviewed, diffed against later revisions, and cited
from UI code without a network round-trip. Prose, code samples and tables are
preserved; navigation, images and the doc-site chrome are stripped.

Read `NEURHOME-REVIEW.md` for the applicability analysis of this app.

| File | Source |
| --- | --- |
| `01-overview.md` | https://developer.android.com/about/versions/17 |
| `02-summary.md` | https://developer.android.com/about/versions/17/summary |
| `03-features.md` | https://developer.android.com/about/versions/17/features |
| `04-behavior-changes-17.md` | https://developer.android.com/about/versions/17/behavior-changes-17 |
| `05-behavior-changes-all.md` | https://developer.android.com/about/versions/17/behavior-changes-all |
| `06-changes-bg-audio.md` | https://developer.android.com/about/versions/17/changes/bg-audio |
| `07-changes-ff-restrictions-ignored.md` | https://developer.android.com/about/versions/17/changes/ff-restrictions-ignored |
| `08-changes-messagequeue.md` | https://developer.android.com/about/versions/17/changes/messagequeue |
| `09-features-contact-picker.md` | https://developer.android.com/about/versions/17/features/contact-picker |
| `10-migration.md` | https://developer.android.com/about/versions/17/migration |
| `12-release-notes.md` | https://developer.android.com/about/versions/17/release-notes |

Notes:

- `02-summary.md` is the full feature/behaviour-change table and is the fastest way to
  re-check the list after a doc revision.
- `…/blog-release` is a Blogger page whose body is injected by JavaScript, so it has no
  static text worth storing; use the URL directly.
- The API-level reference and API-diff pages are not mirrored: they change with every
  beta and are better read live.

## Refreshing

`tools/android17_docs.py` is the snapshot generator (stdlib only, no build dependency).
It re-fetches every page above and rewrites these files in place, so a doc revision shows
up as a reviewable diff:

```bash
python3 tools/android17_docs.py            # refresh docs/android17
python3 tools/android17_docs.py --out /tmp/a17   # dry run somewhere else
```

It keeps the previous file when a page converts to less than 500 bytes, which is what
happens if the article markup moves — a silent overwrite with navigation-only text would
look like a successful refresh.
