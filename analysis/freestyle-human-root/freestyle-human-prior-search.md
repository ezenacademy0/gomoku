# Better human-choice ranking did not establish a stronger Freestyle engine

The original linear model better predicts later human moves on two held-out months.
That does not mean it improves search. This isolated opt-in test used its **unchanged
49 coefficients** only to suggest which legal root moves an existing engine should
search earlier. No match, default change, or claim about playing strength.

## Scope and safeguards
Same C++17 binary in both arms (SHA256
`6c756081b4ae91e6a3f24d7e3f516442ed69de25b95bd969ac65d549184dc35c`),
ordinary 15×15 Freestyle only, 8–24 placed stones. Own win, mandatory block,
verified offensive VCF and the existing opponent-refutation screen precede any
learned scores. Only the screen's fully examined non-refuted options can be promoted;
that means no refutation within this bounded check, **not** proven safety. Preserve
every original surviving root (normally up to 24), protect its first four and four
threats, promote up to three fully checked sites, at most two outside the old set.
A timing margin inside the same turn deadline prevents extra work from extending it.
No NN or external libraries, no learned pruning, no continuation into search leaves.

Trusted history matters: recent *actual* moves are inputs. The experiment records real
incremental BEGIN/TURN play; an ordinary BOARD, even if row order looks chronological,
disables learned ordering rather than guessing. A separate explicit YXHISTORYBOARD
command accepts alternating absolute B=1/W=2 from the start and checks board size,
counts, occupancy and absence of prior wins. Invalid input is rejected transactionally.
Custom-command header arguments are not strictly rejected by this research binary;
the verifier sends commands without trailing tokens (not a production interface).

## Frozen, paired engine observations at 250 ms
The earlier **offline** human metric is not part of this gate. An independent
prospective Freestyle decision bank supplied two qualifying strategic boards and
one direct positive control; two other slots did not qualify. There was no post-hoc
substitution. In both strategic positions the model path was reached on validated
chronology, but only **three** vetted roots remained and all were protected by the
first-four policy. Neither arm had an added or promoted move:
- Both produced the same independently proved quiet win.
- Both picked the same unresolved defense. Of the options, 209 were proved losing;
  three remained unresolved, not safe or drawn.
- Both took the same direct winning overline, correctly bypassing the learned scorer.

Six legal, on-time protocol responses, no graded improvement or regression. On **18
different newly seeded non-graded boards**, the scoring path ran on 17 and an existing
VCF guard returned on one. Only one root expansion added a move; no added move was
ultimately chosen. The two engines returned a different move once, without independent
adjudication. Max observed wire time was 214.6ms control and 214.1ms candidate;
neither number is a hard realtime guarantee. Native feature parity: 3,770 legal
actions matched the offline model to ≤3.6×10⁻¹⁵; 216 membership/priority checks passed.
The root scoring/merge microcheck averaged 9.5μs across varying screening masks
(not the time for an entire turn).

**Decision:** keep in research. The learned human ordering signal is real; this
protected root integration did not yield improved playing decisions. Do not weaken
tactical safeguards or retune on the disclosed banks to manufacture a difference.

[Reproduce the research binary](REPLAY.md) · [Independently checked decisions](../freestyle-human-engine-gate/README.md) · [Chronology, rollback, and tactical bypass QA](../freestyle-human-wire-v1/README.md). Changing the ordinary rule midgame alone does not erase chronological state; use RESTART between games or rule changes.
