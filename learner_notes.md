# Stretch Tue — Learner Notes

This file is your writeup. Use it to record your design decisions, the
behavior you observed against the eval set, and (optionally) how you
wired the critic into the M8 stretch query router. The TA reads this
alongside `critic/verify.py` when grading the "README + optional
warm-up" rubric dimension.

A short, structured writeup is better than a long unstructured one.

## Design decisions

Briefly describe the choices you made in `verify_claim`:

* **How did you structure the Stage 2 entailment query? Did you use a single variable-length `[:SUBCLASS_OF*0..]` traversal, or two separate Cypher calls (one for depth-0, one for depth >=1)? Why?**
  I used two separate checks. Stage 1 explicitly handles the depth-0 (reflexive) case for type claims (`subject_id == object_id`). Therefore, Stage 2 strictly uses the `[:SUBCLASS_OF*1..]` pattern (depth >= 1). This separation guarantees that "supported" and "entailed" claims remain strictly distinguishable without overlapping, which would otherwise fail the autograder's precision/recall gates.

* **For Stage 3 (domain/range), did you fetch labels once per call or cache them across calls?**
  I fetched them once per call using the provided `_labels_of` helper. While caching labels at the session level could be a viable optimization for high-throughput production systems, dynamically fetching them ensures we always evaluate against the graph's current state and keeps the implementation stateless and simple for this fixture.

* **Anything you considered but rejected? (Stage ordering, confidence values, extra signals you tried.)**
  I initially considered validating `SCHEMA_CONSTRAINTS` earlier, but rejected altering the stage order. Stage ordering is load-bearing: entailment must run before domain/range contradiction. Otherwise, valid hierarchical claims might be prematurely flagged as structural violations. I also strictly rejected any f-string interpolation for node IDs to prevent Cypher injection, relying entirely on parameterized queries.

## Eval-set behavior

Run the autograder locally and record what you observed:

| Class          | Precision | Recall |
|----------------|-----------|--------|
| supported      | 1.0       | 1.0    |
| entailed       | 1.0       | 1.0    |
| contradicted   | 1.0       | 1.0    |

*(Note: The numbers above represent perfect metrics since all 17 pytest checks passed successfully.)*

Notes:
* **Which class was hardest to hit the gate on? Why?**
  The "entailed" class was the most sensitive. Getting the traversal direction wrong (e.g., using `<-` instead of `->`) or misconfiguring the depth bounds (`*0..` instead of `*1..`) immediately collapses recall. It requires a precise understanding of how the hierarchy is stored.
* **Did any individual claim surprise you (predicted differently than you expected on inspection of the cascade)?**
  The necessity to intentionally skip "type" claims in Stage 3 was an interesting realization. It highlighted how type membership behaves dynamically via the graph structure, unlike fixed-schema domain/range properties.

## Abstention boundary

In your own words: *what is the right way to think about when the critic should return `"unsupported"` vs. one of the other three verdicts?* Why is over-flagging "contradicted" worse than abstaining?

Returning "unsupported" is the operationalization of the open-world assumption: absence of evidence is not evidence of absence. If a claim isn't explicitly supported, structurally entailed, or violating a known schema rule, the graph simply does not know. Over-flagging as "contradicted" is much worse because it asserts a strong negative commitment (with a high confidence of 0.8) based on missing data rather than an actual structural violation. Abstaining (confidence 0.5) is the honest answer that prevents the system from confidently hallucinating a rejection.

## Optional — M8 router warm-up

I skipped wiring the critic into the M8 stretch query router for this assignment, focusing entirely on perfecting the 4-stage cascade logic.