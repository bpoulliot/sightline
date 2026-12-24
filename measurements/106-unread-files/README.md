# Item 106 — files that gave no text, against D30's verdict on each

`unread.py` reads one run's review files and the cached courses behind them, in place and read-only,
and prints counts only (course ordinal, extension, reason, verdict). It holds no file name, title or
id, and refuses to print anything that is not a known code or a count. `counts.json` has its output
on both builds.

- **Run:** 2026-12-23, run `a81bbbf4` (`v0.3.0`), all 11 courses with a review file; every one has a
  cached document. 366 PDF and Word files, all of them read (no sampling).
- **Two readings.** *Recorded*: the files the run's row passes recorded as unreadable, against D30's
  records in the same review file. *Reread*: every file read again from the export's bytes. The two
  agree in every cell.
- **Self-test, both directions:** four synthetic PDFs (text, a scan, fonts with no map, text inside
  a form object) must each land in their own cell, and a reason no code covers must read `other`.

| Reason | Files | D30: no text layer | D30: could not read | D30: nothing about the text |
|---|---|---|---|---|
| Fonts map glyphs to no characters | 13 | 0 | 0 | **13** |
| No text found on the pages | 24 | 19 | 0 | **5** |
| Bytes never acquired (64 PDF, 4 Word) | 68 | 0 | 68 | 0 |
| **All** | **105** | **19** | **68** | **18** |

The 18 are in 3 of the 11 courses (1, 10 and 7 files). No Word file whose bytes were acquired failed
to read.

**After the build** (`after`, the branch's image over the same volume mounted read-only): D30 asks
about exactly those 18 and reports the same 19. The script ends the run if a file is both.

**Not determined:** whether any of the 18 can be used with a screen reader. Nothing here tests that,
which is why the file is asked about and not reported.

```sh
docker exec -i sightline python - --run a81bbbf4 < measurements/106-unread-files/unread.py
```
