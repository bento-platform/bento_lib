# Bento Censorship Engine

In a genomics context, with clinical and phenotypic metadata, we end up with sensitive counts data even when summarizing
data inside a dataset that we need to censor adequately to mitigate re-identification.

In order to adequately censor data across a variety of variables, we need to be able to apply rules that differ 
depending on which of these variables are being queried.

Queries must be **denied by default**: in the absence of explicit allowances via a set of rules, the most conservative
(restrictive) path must be taken.

The Bento Censorship Engine implements this using a tag-based system, for grouping fields together, and by mapping the 
two following inputs to a set of censorship rules to apply to a particular counts-returning query:

1. A set of queried fields mapped to a set of tags (which are used to select fields for applying rules to), e.g.:
   ```json
   {"age": ["level0", "sociodemography"], "disease": ["level1", "phenotype"]}
   ```
   Then, the `age` field can be selected with the `level0` tag (for example), to limit what queries involve `age`.
   **Note:** all fields present in the dictionary will be considered "queried", and corresponding rules will be applied.
2. A list of rules to apply, which are applied 


## Concepts for developers

### Rules

Rules should be:

- **deny-by-default** rather than *allow-by-default*: in other words, rules should widen the allowed set of queries 
  after being applied, rather than narrowing. In this way, if a rule is mis-written, we get *fewer* allowed queries than
  anticipated, rather than *more*.
- **idempotent**: applying a rule more than once should not change the outcome. This is very important, since it allows
  rules to overlap (or be applied more than one time, e.g., once as a base rule and then again as a runtime rule).
