# Prose gate report

Run of the `prose-gate` skill across every document in this repo, 2026-08-22.
Register chosen per file: academic for the paper and the baseline CPU model,
essay for the build guide, the energy method, the README and the worklog.

The governing rule of that skill is count, compare to threshold, cut to the
threshold, never to zero. Em dashes and italics are its one absolute, and the
requirement there is to rebuild the sentence each mark was serving rather than
delete the mark and leave the syntax leaning on nothing.

## Counts before and after

| File | Gate | Before | Limit | After |
|---|---|---|---|---|
| the-temporal-generator-machine.md | em dash | 28 | 0 | **0** |
| | italics | 62 | 0 | **0** |
| | every other gate | pass | | pass |
| minimal-cpu-model.md | em dash | 2 | 0 | **0** |
| | italics | 12 | 0 | **0** |
| tgm0r-build-guide.md | em dash | 3 | 0 | **0** |
| | italics | 3 | 0 | **0** |
| tgm0r-energy-measurement.md | em dash | 1 | 0 | **0** |
| README.md | em dash | 3 | 0 | **0** |
| | italics | 4 | 0 | **0** |
| | rule of three | 2 | 12/10k | 1 (preserved as voice, below) |
| tgm-v09-worklog.md | italics | 11 | 0 | 11 (not edited, below) |

Six of the seven documents pass. The two exceptions are explained below and
both are deliberate.

## Paragraph variance, the gate that matters most

Standard deviation of paragraph length as a percentage of the mean. The skill
calls it the strongest statistical tell and the least often checked. Every file
was already far above its floor before this pass, and nothing here moved it.

| File | Variance | Floor |
|---|---|---|
| the-temporal-generator-machine.md | 95% | 25% |
| minimal-cpu-model.md | 89% | 25% |
| tgm0r-build-guide.md | 109% | 40% |
| tgm0r-energy-measurement.md | 66% | 40% |
| README.md | 103% | 40% |
| tgm-v09-worklog.md | 164% | 40% |

No section endings were rewritten and no asymmetry was manufactured. The skill
asks for a deliberate break in uniformity only when the arithmetic says the
prose is uniform, and here it says the opposite. Paragraphs in the paper run
from 1 word to 282.

## What the dashes were doing

Hand-classified before rebuilding. Of the 28 in the paper, 24 were appositive:
statement, dash, here is what I mean. Four carried momentum. Both kinds were
rebuilt, because the rule is about intelligibility rather than frequency.

Most became a full stop and a second sentence. Five were not prose at all but
table row markers (`| [dash] 4 compute |`), which became plain labels. One was a
parenthetical list that reads better in brackets. Two examples:

- `so the claim was wrong as stated [dash] but the reason matters more than the
  correction` became two sentences, and the second one now has to stand on its own.
- `costs the entire conditional-port mechanism [dash] the thing that took the
  capability score from 40% to 60%` became a full stop followed by "That
  mechanism took the capability score from 40% to 60%".

## What the italics were doing

Three distinct jobs, and only one of them was stress.

**Mathematical variables, 23 instances.** `*t*`, `*r*`, `*p*`, `*c*`, `*k*`, `*i*`, `*N*` in the source. Italic variables are a typesetting convention, not emphasis.
These became code spans, which carries the same distinction in syntax that a
reader can see.

**Structural annotation, 16 instances.** Labels such as `*Found by bug.*` sitting
under a finding heading. These are tags rather than stressed words, so they
became bold, which the gate does not restrict and which reads as the label it
already was.

**Genuine stress, 23 instances.** These needed real rebuilding, since the whole
objection to a stressed italic is that most readers never execute the
instruction. Each was rewritten so the emphasis falls out of word order:

| Was | Became |
|---|---|
| a notion of `*next*` | the machine knows which instruction comes next |
| These designs `*relocate*` the bottleneck | These designs move the bottleneck rather than remove it |
| predicates that gate `*this*` cycle | predicates that gate the current cycle |
| projects forward from `*now*` | projects forward from the current cycle |
| constant `*power*`, not constant time | constant power rather than constant time |
| is a `*wiring pattern*` over the existing lane | is only a wiring pattern over the existing lane |

## Preserved as voice

**"Control, arithmetic, and addressing."** Flagged as a rule of three in the
README. It is the paper's own subtitle, it enumerates three things that are
actually three, and it is the author's framing repeated verbatim. A recurring
construction that appears in the author's unedited writing is voice, and this
one appears in the title.

## Declined to cut

**The README's second rule of three, since removed by the same route.** The gate
was matching "mechanisms, dispatch and time" inside a five-item list, a substring
of a longer enumeration rather than a triple. The counter now checks that a
triple heads its list before counting it, so that row dropped from two to one.

**Nothing, on the italic false positives.** An earlier run of this pass reported
italic spans for `reports/signoff/*/sta/*/max.rpt`, for `d1*k + v`, and for the
README's `(A*STATE + B*C + D) >> E`. The counter was reading asterisk pairs
inside code as emphasis. Rather than edit a glob, an expression and the defining
operation of the machine to green a column, the gate itself was fixed to strip
fenced blocks and inline code before counting. Those rows now read zero honestly
rather than by concession.

**Sample size.** The README is 862 words and the thresholds extrapolate to
10,000, so the single surviving instance reads as 13.3 per 10k against a limit
of 12. At this length one instance breaches almost any threshold. The skill says to read the
raw count and use judgment, so that is what happened here.

**The worklog, entirely.** `tgm-v09-worklog.md` still holds 15 italic spans,
five of them multiplication inside code. It was not edited, because both the
README and the paper describe it as the unedited development log across all 23
versions, and that description is the whole of its evidentiary value. Editing
it to pass a style gate would make the description false and would quietly
revise the record of how the work actually went. It is reported here and left
alone on purpose.

## This report's own gate result

It passes. It quotes the markup under discussion inside code spans, which the
gate now strips, so a document about removing italics can show italics without
failing for it.

## What did not change

No claim, number, citation, or finding was altered. Every rewrite in this pass
is a sentence-level change to how something is said. The evidence standard in
Part 6, the error log in Part 7, and every figure in the paper are untouched.
