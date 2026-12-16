# The gold set: reviewing a course by hand

This is the operator's checklist for the gold set (roadmap item 88): a few pilot courses reviewed
by hand on the review screen, every row rated, so the machine's proposals can be compared with a
person's ratings. Until this exists nothing measures how often a proposal matches what a reviewer
records. Items 12b (effort costs), 52, 66, 75 and 86's next step all measure against it.

**It is a yardstick for Sightline, not a score.** The comparison counts where a proposal and a
reviewer's rating agree and where they differ, per row and per tier. It never adds those counts up
into one figure for Sightline, for a course or for anybody (SPEC §01, §11). Reviewed courses
calibrate rows and detectors against human judgement; they are never a model that other courses
are scored against (item 66's guard on method).

**No session runs this.** The reviews are the operator's own, on the pilot host, over courses the
pilot has already run. What goes back to the roadmap is the comparison's counts, and nothing else.

- [Which courses](#which-courses)
- [Reviewing one course](#reviewing-one-course)
- [The comparison](#the-comparison)
- [What goes back](#what-goes-back)

## Which courses

Decided 2026-12-16 (operator): **three of the seven reviewed RSI pilot courses: one small, one
middle-sized and one large.** Which counts as which size is the operator's call (the number of
pages, files and assignments a run showed is one measure). Choose them before you start, and keep
which run-store course id is which size on the host only.

Each course is compared with the proposals its review file holds: a rating records the proposal it
replaces beside it (SPEC §09), so the comparison is against what the reviewer saw.

The app on the pilot host must be a version that includes item 88. Earlier versions have no
minutes form on the review screen and no `sightline.goldset` command.

## Reviewing one course

Open the course's review at `/review/<course id>`. Your name is set under **Reviewer** on
Settings, or comes from sign-in; every rating and the minutes are recorded under it.

1. **Start the clock** when you open the review. Count every session spent on this course, and
   nothing spent on another.
2. **Rate every row.** Go through each category in the instrument's order and record a rating on
   every criterion, including the ones you agree with:
   - On a Tier A, B or D row the proposal is selected. If you agree, record it unchanged: that
     records a confirmation, and an unrecorded row counts as *not reviewed*, not as agreement.
   - On a Tier C row nothing is selected. Choose a rating, No Response included.
   - Rate what you see in the course, as you would without Sightline. Use the evidence and the
     Canvas links to check, not to decide for you.
   - A rating recorded twice keeps both records; the latest is the one that counts.
3. **Write a note where the review pass missed or over-reached,** starting with one of two tags,
   so the comparison can count it:
   - `Missed:` the pass did not locate something you counted. Say what kind of thing and where
     it is in general terms, for example `Missed: a response-time statement on the start page`.
   - `Over-reached:` the pass located or proposed something you did not count. For example
     `Over-reached: two of the flagged images are decorative`.
   - Any other note is counted only as *a note*. The comparison never prints a note's text, and
     it reads nothing in a note but the tag at its start.
4. **Check nothing is left.** The category index's *Questions with no rating recorded* column
   should read 0 in every category, and every other row should have a recorded rating. The
   comparison reports how many rows of each course have none (`unrated`).
5. **Record the minutes.** On the review's index, under **Time this review took**, enter the
   whole minutes the review took, every session together, and press **Record the minutes**. If you
   get it wrong, record it again: the latest figure is the one counted. Item 12b needs this figure.

## The comparison

Run it where the reviews are, inside the app's container on the pilot host, naming the three
courses by their run-store course ids (the last part of each review's address):

```sh
docker compose exec sightline python -m sightline.goldset <id> <id> <id>
docker compose exec sightline python -m sightline.goldset <id> <id> <id> --json
```

It reads the run store and each course's review file and writes nothing. It names the courses
`course 1`, `course 2` and `course 3` in the order given, so give them small, middle, large. It
refuses, and prints nothing on stdout, for a course with no recorded ratings, a course the store
does not know, or the same course named twice.

What it prints, all counts:

- **Per course:** rows in the review, rows reviewed, rows `unrated`, rows where the reviewer
  recorded the proposal (`agree`), and the minutes recorded (or *not recorded*).
- **Per tier, per row, and in total,** for reviewed rows only: exactly one outcome each,
  - `agree`: the reviewer recorded the proposal;
  - `one_band` and `more_than_one_band`: both ratings on the band scale (Sufficiently Present,
    Minor, Moderate, Major), one step or more apart;
  - `no_response_rated`: the pass left the row at No Response and the reviewer rated it;
  - `reviewer_no_response`: the pass proposed something and the reviewer recorded No Response;
  - `not_applicable_differs`: any other difference, where one side is Not Applicable;
- and, against the notes: `machine_evidence` (rows where the pass located a finding or a
  verified quote), `noted`, `noted_missed`, `noted_over_reached`, and `missed_without_evidence`
  (a `Missed:` note on a row where the pass located nothing).

Rows are named by pack and code (`uccs-oscqr-rsi:14`). The comparison's own check refuses to
print anything that is not a row code, a pack id, a course's position or a count, so no course
text, quote, note or name can reach its output.

## What goes back

The `--json` output, or the table, as it was printed. Nothing else: never a course, a course id,
a quote, a note or a person's name. A later item commits the counts beside the measurement that
uses them.
