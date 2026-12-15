# Independent replication notes

## Scope and execution

The method was taken only from `REPLICATION_SPEC.md` and `SCHEMA.md`, after
reading `AGENTS.md`. The only input data read during development and validation
were `data/synthetic_input.csv`. No other data were sought, no network was used,
and no data rows were printed. The synthetic results have no substantive meaning.

Run from the project root:

```sh
python replication/replicate.py data/synthetic_input.csv replication/output_synthetic
```

The script accepts any input and output paths supplied on the command line and
contains no absolute paths. It uses only the Python standard library, pandas,
NumPy, SciPy, and scikit-learn. It creates the output directory if needed and
writes the four CSV filenames and column orders specified in the method.
An existing file with one of those four names is overwritten. No index column is
written and no output values are explicitly rounded.

## Ambiguities and choices

Each bullet records a separate interpretation or implementation choice, including
numerical conventions that the method leaves unspecified.

- **Bootstrap seed:** use `20261103`. NumPy `SeedSequence(20261103).spawn(51)`
  supplies one independent child stream per analysis; each stream is consumed by
  `default_rng` (PCG64 in the tested NumPy version).
- **Bootstrap stream assignment:** the first 48 streams are assigned in era order
  `2000-2016`, `2017-2021`, `2022-2026`, then position order `QB`, `RB`, `WR`, `TE`,
  `OL`, `DL`, `LB`, `DB`, then model order M0, M2. The remaining three streams go
  to the pooled models in era order. M0 and M2 use independent bootstrap streams;
  no paired comparison between these two models is requested.
- **Pooled bootstrap strata:** although the uncertainty paragraph says
  "segment's rows," apply its procedure to pooled-era rows too. Resample within
  outcome class across the whole era, without also fixing position counts. This
  follows the specified outcome-only stratification.
- **Era-change bootstrap:** reuse the independently generated pooled-era draws
  used for those eras' own intervals, subtracting oldest-era draw b from
  newest-era draw b. No second set of draws is generated for the change interval.
- **Bootstrap implementation:** draw row indices uniformly with replacement in
  each class, in batches of 64, drawing positive indices before negative indices
  within each batch. Calculate AUC from the resulting score multiplicities. Ties
  receive half credit. This is the same statistic as recomputing ROC AUC on the
  resampled rows, without refitting or changing any fixed out-of-fold scores.
- **Percentile interpolation:** use NumPy's linear quantile method at 0.025 and
  0.975 for all bootstrap percentile intervals. The exact finite-sample quantile
  convention is not specified in the method.
- **AUC endpoints and logits:** clip only arguments to logit to
  `[epsilon, 1 - epsilon]`, where `epsilon = np.finfo(float).eps` (approximately
  `2.220446049250313e-16`). Apply this to the segment point AUCs for pooling and to
  bootstrap AUCs for their logit SDs. Report raw point AUCs, bootstrap percentile
  bounds, fog, and era differences without clipping. The method does not define
  what to do with logit(0) or logit(1).
- **Classifier defaults:** keep scikit-learn defaults for settings not specified,
  including a fitted intercept and `tol=1e-4`. Use `l1_ratio=0.0` in scikit-learn
  1.8 and newer, or `penalty="l2"` in older versions. Both express the requested
  L2 model. An unconverged fit raises an error rather than silently contributing
  scores. No classifier random seed is needed for this deterministic lbfgs fit.
- **Fold reuse across models:** create the specified cross-validation object
  afresh for each analysis. Thus M0 and M2 on the same segment have identical
  folds. Preserve input file order within every subset; never sort by
  `source_row`, position, or year before splitting. Interpret the 25 splits as
  five consecutive groups of five folds, one group per repeat.
- **Repeat AUCs:** combine the five held-out folds within each repeat before
  computing that repeat's AUC; take the sample SD of those five AUCs. The main
  AUC is calculated separately from each row's mean probability across repeats.
- **Pooled feature encoding:** append eight numeric position indicators in the
  listed position order after the 14 M2 features. Retain the fitted intercept
  along with all eight dummies, as implied by the specified classifier defaults.
  There are no position interactions or additional pooled features.
- **Missing features and flags:** fill unavailable z-scores with zero, including
  body z-scores if the schema's promise that those are complete is violated.
  Encode the supplied DNP flags directly as 0/1; do not recompute them from test
  availability. A missing z-score with a False flag still becomes zero. A
  supplied nonmissing test value is used even if its DNP flag is True; the schema
  promises that inconsistency will not occur, and no correction is specified.
- **Schema failures and sparse segments:** missing required columns, malformed
  model/filter fields, or a
  segment with fewer than five observations of either class cause an explicit
  error, not row deletion, fold reduction, or omission of an output segment.
  A segment with zero bootstrap logit variance also causes an explicit error
  at pooling, since the method gives no rule for singular within-segment
  variances. No undocumented positive variance floor is added.
- **REML numerical method:** minimize the intercept-only negative restricted
  log likelihood over nonnegative variance, explicitly comparing with zero.
  Use bounded scalar optimization (`xatol=1e-12`) and supplement it with
  derivative roots on a 512-point logarithmic variance grid to check additional
  local minima. Choose the candidate with the smallest objective. The finite
  upper bound is beyond the region where this objective can decrease.
- **Generalized Q:** recompute the weighted mean at every candidate variance,
  rather than fixing it at the REML mean. In production, k is eight and the
  chi-square degrees of freedom are seven. Solve the two Q equations with
  `brentq` (`xtol=1e-14`, `rtol=1e-12`), expanding the upper bracket as needed.
  Truncate each bound independently to zero when Q(0) is at or below its target.
- **Shrunk interval interpretation:** treat estimated `mu`, `tau2`, and segment
  standard errors as fixed, using exactly the specified posterior SD and 1.96
  multiplier. No uncertainty term for the estimated mean or variance is added.
- **Tied fog ranks:** use descending competition ranks (`method="min"`): tied
  groups receive the same smallest rank, with subsequent ranks skipped. If
  `tau2=0`, all eight groups have identical shrunk AUCs and receive rank 1. The
  specification does not state a tie convention or tie-breaking rule.
- **Output order and precision:** order rows by the eras and positions listed
  above, with M0 before M2. Use pandas' default full-precision float
  serialization, without formatting or rounding values. The specification fixes
  columns and row counts but not row order.
- **Scores below chance:** do not reverse model scores, force AUC above 0.5, or
  restrict fog to [0, 1]. The specified fog formula permits values above one.
- **Deterministic numerical execution:** set numerical-library thread-count
  environment variables to one before importing those libraries. No parallel
  fits or bootstrap workers are used. Reproducibility was checked within the
  tested dependency versions; the specification does not pin versions, and
  cross-version or cross-platform bitwise equivalence is not promised.

## REML implementation and hand check

Write `v_s = se_s^2`, `w_s(t) = 1 / (v_s + t)`, and
`m(t) = sum(w_s(t) * l_s) / sum(w_s(t))`. Omitting constants independent of t,
the negative restricted log likelihood minimized by the script is

```text
f(t) = 0.5 * [sum(log(v_s + t)) + log(sum(w_s(t)))
              + sum(w_s(t) * (l_s - m(t))^2)].
```

The generalized Q statistic is the final sum in brackets. Its monotone decrease
allows root finding for the Q-profile interval. This is an inversion of Q, not a
likelihood-profile or Wald interval for the REML estimate.

For a hand-made example, take four logit effects `[-0.4, -0.1, 0.1, 0.4]`, each
with variance `v=0.04`. The mean is zero and the sum of squared deviations is
`0.34`. With equal variances, REML has the closed form

```text
tau2 = max(0, 0.34 / (4 - 1) - 0.04)
     = 0.07333333333333336.
mu   = 0.
Q(t) = 0.34 / (0.04 + t).
```

Using three degrees of freedom gives a Q-profile lower bound of zero and upper
bound `0.34 / chi2.ppf(0.025, 3) - 0.04 = 1.5355673426493488`. The numerical
implementation agreed with the analytic estimate, mean, and both bounds within
`1e-8` absolute tolerance. Additional hand-made equal-variance cases checked an
exact zero-variance optimum with both Q bounds zero, and an interior optimum
with a strictly positive lower Q bound. These small examples validate the
general function with k=4; the actual pooling uses k=8 and seven degrees of
freedom as required.

## Validation on synthetic input

The synthetic input contains 9,000 rows; the specified sample contains 8,730
rows in 24 segments. Every segment has at least five rows in each outcome class.
The script writes 48 segment-model rows, three pooled-era rows, one era-change
row, and 24 partial-pooling rows, with exactly the requested column order.

Validation performed:

- Compared all four CSV files byte for byte across repeated complete executions;
  every file was identical.
- Verified all segment and pooled-era sample/class counts directly against the
  synthetic analysis sample, without printing rows.
- Independently reconstructed M0 and M2 out-of-fold predictions for one segment
  by accumulating held-out predictions and counting each row's appearances;
  every row had five predictions, and both the averaged-score AUC and the
  repeat-AUC sample SD matched the written values.
- Compared 137 stratified bootstrap draws on a hand-made example with tied
  scores against direct `roc_auc_score` calculations on exactly the same
  sampled rows; agreement was within `1e-15` absolute tolerance.
- Checked the REML and Q-profile hand examples above, finite endpoint logits,
  exact output shapes and columns, finite numeric outputs, fog identities,
  nonnegative heterogeneity estimates, ordered intervals, and descending ranks.

Tested versions: Python 3.14.7, NumPy 2.4.6, pandas
3.0.5, SciPy 1.18.0, and scikit-learn 1.9.0. The final implementation's internal
elapsed times on two complete runs were 2.195 and 2.527 seconds, excluding import
and interpreter startup time. A third run took 2.881 seconds internally and
6.970 seconds for the entire process including imports and interpreter startup;
its four CSV files were again byte-identical. An earlier first run took 5.010
seconds internally. These are
timings on random synthetic data, not evidence about the study's real results.

## Potential problems or limitations in the specification

- **Undefined endpoint logits:** AUC can equal zero or one, especially in small
  segments or bootstrap samples. The unmodified logit and its bootstrap SD can
  then be infinite or undefined. The clipping rule above resolves an unspecified
  numerical case, but a frozen comparison protocol should specify it explicitly.
- **Zero within-segment variance and insufficient samples:** constant scores
  can give a zero bootstrap standard error, while a very small outcome class
  cannot support all stratified folds with both classes. The specification gives
  no fallback; the script fails clearly instead of changing the sample or model.
- **Conditional bootstrap uncertainty:** holding the fitted out-of-fold scores
  fixed measures resampling uncertainty conditional on those scores. It omits
  variation from refitting, fold assignment, and the training process. This is
  exactly what the method requests, but its intervals should be interpreted
  accordingly.
- **Conditional shrinkage uncertainty:** the prescribed posterior SD treats the
  estimated population mean and between-segment variance as known. At `tau2=0`,
  all shrunk intervals collapse to a point even though the population mean is
  estimated with uncertainty. This is a substantive limitation of the requested
  interval formula; the implementation intentionally follows it.
- **Ranking when pooling is complete:** all eight shrunk fog values tie when
  `tau2=0`. A unique top three is then undefined without an explicit tie rule.
- **Incomplete numerical reproducibility rules:** software versions, solver
  tolerance, percentile interpolation, endpoint treatment, tie ranks, and pooled
  bootstrap stratification are not all frozen in the method. The choices above
  make this implementation deterministic but should be considered when tracing
  discrepancies in the later comparison.

No algebraic inconsistency was found in the specified REML, Q-profile, fog, or
shrinkage formulas. The uncertainty qualifications above are limitations, not
reasons to substitute a different method. No real-data comparison was performed;
only the main session can make that comparison under the stated access rules.
