# Item 84: every row about one passage in a row, against one row across every passage

**Outcome: closed, not built.** Asking passage by passage cuts the host's prompt evaluation by 13 to
17 %, but that is 1.2 and 1.4 % of a pass, and the large course's pass as a whole was not faster. The
quotes stay within what two row-by-row passes differ by.

Counts, row codes and course sizes only. The passages and answers stay out of the repository.

## Setup

- **Asked:** the RSI rows the pack routes, over the passages of each row's scope (item 100), Word and
  PDF files as its terms send them, identical text once a row. Row stops (item 101) and template
  sharing (item 102) are not applied, so both orders send the same requests to the byte.
- **Courses:** two cached pilot courses, read only. *Small*: 79 questions on 25 passages. *Large*: 372
  questions on 142 passages.
- **Orders:** *row* is today's. *Passage* asks every row about one passage, then the next passage.
  *Newline* is row order with one newline after the system message (item 82), a same-order pass whose
  answers can differ. Each pass ran uninterrupted.
- **Model:** `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), Ollama 0.40.21, `num_ctx` 32768, thinking
  on, one call at a time, no Sightline run active. 2026-12-24, 05:20 to 11:28 local. No call waited
  long for another client.

## Time

Seconds. *Reused* is the host's own `prompt_eval_cached_count`.

| | prompt tokens | reused | prompt evaluation | generation | both | wall |
|---|---|---|---|---|---|---|
| **Small**, row 1 | 78,079 | 2,534 | 108.9 | 1,420 | 1,529 | 1,531 |
| small, row 2 | 78,079 | 3,053 | 108.1 | 1,420 | 1,528 | 1,531 |
| small, newline | 78,158 | 3,033 | 108.4 | 1,380 | 1,488 | 1,491 |
| small, **passage** | 78,079 | 16,849 | **90.3** | 1,391 | 1,482 | 1,484 |
| **Large**, row 1 | 379,941 | 17,856 | 526.9 | 4,363 | 4,890 | 4,903 |
| large, newline | 380,313 | 17,912 | 527.5 | 4,394 | 4,922 | 4,934 |
| large, **passage** | 379,941 | 70,481 | **456.8** | 4,461 | 4,918 | 4,929 |
| large, prompts only, row | 379,941 | 12,714 | 530.7 | | | 543 |
| large, prompts only, passage | 379,941 | 70,481 | **454.3** | | | 463 |

- **The saving is real, repeats, and is small.** 18.6 s of 1,529 on the small course; 70 s of 4,890 on
  the large one, and 76 s when the prompts were sent again with the answers cut at one token.
- **There is little to save.** Prompt evaluation is 7 % and 11 % of a pass. The rest is generation,
  which no order shortens and which moves by up to 98 s between passes of the same requests.
- **By the rule** (both `passage` faster than every `row` pass, on both courses) it saves time on the
  small course and not on the large one. A test on whole passes cannot see an effect of 1 %; the
  prompt evaluation column can, and it is what says the effect is 1 %.
- **With row stops** (item 101), worked out from these answers, 58 and 346 of the questions remain and
  the saving is 15 s of 1,194 and 70 s of 4,527: the same share.

### Why so little is reused

The host's log gives, for each call, how many leading tokens it had in common with a prompt it kept.
In passage order that is about half of every prompt on the small course; the host reused 22 %.

This model can resume only from a state the host saved, and the host saves one 1,024 tokens before the
end of a prompt, one 4 before the end and one near the start. The question and rules come after the
passage and take a few hundred tokens, so the saved state falls inside the passage only when the
passage is long. A passage of under about 600 words is evaluated again for every row, in either
order. Reusing everything the prompts share would save about 3 % of the small course's pass and
4 % of the large one's.

## Quotes

A quote is *kept* when the other run has an overlapping quote in the same passage (item 33's rule).

| | lost | share | places left with no quote |
|---|---|---|---|
| **Small**: passage, of row 1's quotes | 16 of 171 | 9.4 % | 1 of 40 |
| small: row 1 and row 2, each of the other's | 22 of 170, 22 of 171 | 12.9, 12.9 % | 4 of 39, 5 of 40 |
| small: newline against the row passes, both ways | 19 to 33 of 170 to 179 | 11.1 to 18.4 % | 2 to 6 |
| **Large**: passage, of row 1's quotes | 38 of 655 | 5.8 % | 2 of 144 |
| large: row 1 and newline, each of the other's | 97 of 713, 91 of 655 | 13.6, 13.9 % | 13 of 149, 8 of 144 |

**The order changes answers exactly where it saves time.** Row 1 against passage, call by call:

| | calls | same number of tokens generated | same quotes, to the character | quotes lost |
|---|---|---|---|---|
| host reused the same number of tokens in both | 318 | 318 | 318 | 0 of 409 |
| it reused another number | 133 | 12 | 69 | 54 of 417 (13 %) |

That is item 82's reading of the host's log, now seen call by call: an identical request gets an
identical answer while the host resumes from the same place, and another when it does not. Of the two small `row`
passes the host resumed one call from the same place, a prompt it had 947 tokens of, and that one
answer did differ. So the rule has one exception in 319.

## What changed during the run

`order.py` says each of these where it happened, and the commits show the order.

1. Calls took twice the time planned for. The passes were reordered and the prompts-only passes
   added before any quote was read.
2. The newline pass was dropped for the large course, then put back. A second `row` pass there would
   have shown no variation at all: the host was reusing the same 48 tokens of every prompt, and the 9
   calls made before it was stopped came back identical. Putting it back came after the passage pass's
   loss on that course was known, and before the newline pass's answers were.

So the large course has no plain repeat that differs. Against a plain repeat, which by those 9 calls
would have lost nothing, its 5.8 % would not hold. The time decides the outcome either way.

## What this does not say

- Two courses, one pack, one model on one host. A host that keeps the state at the end of the passage,
  or a model that can resume anywhere, would reuse more, up to the 3 to 4 % above.
- Putting the question before the passage, or changing its length, was not tried.
- Losing a quote is not losing one a reviewer wants. Only the gold set (item 88) can say that.

## Files

- `order.py`: the harness, with the rule in its docstring. It resumes from one line per call, holding
  spans and counts, and runs a self-test in both directions before any command.
- `hostlog.py`: reads the host's log into numbers. 12 % of the prompts-only calls and 1 % of the others
  match no line or several, and are left out of the `host_log` counts.
- `counts.json`: the report.
