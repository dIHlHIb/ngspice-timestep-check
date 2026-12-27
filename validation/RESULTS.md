# Reproducing the measurements

All circuits here use original, illustrative parameters. This is a numerical experiment with ngspice 47. [The decision rule](../RULE.md) and [validation plan](PLAN.md) preceded the test circuits. The README demonstration is separate.

## Check the failure first

From the folder containing stepcheck.py, run

```sh
python3 validation/replay.py 21 6 --limit 170f
```

This deliberately changes only the limit **after** the test. The level-3 MOS NOR plus buffer returned 1227.959982 ps ± 10.559 fs. The reference was 1227.976929 ps, 16.947 fs away. The two finest references differ by 0.065 fs. Accepted counts 745, 1477, 2942 and apparently good convergence did not protect this case. The user's error was 173.256 fs. The preset 190 fs limit gave a correct WITHIN. At 170 fs the same output gives an incorrect WITHIN. Do not count this second decision among the 240 preset tests.

## What the 240 trials mean

Use circuit numbers 1–30 and setting indices 0–7 with replay.py. The files in [decks](decks) include eight passive or coupled examples plus a tank, four op-amp circuits, diode and converter examples, MOS logic and analog circuits, two rings and four bipolar stages. [Measurements](decks/cases.json) give the exact expressions. [Settings](settings.json) list the integration options and the divisor of stop time used for TMAX. TSTEP is always stop/100. The default, loose, Gear, adaptive, fine, first-order, fine Gear and loose fine settings share each circuit's reference. These are 240 user traces and 94 distinct circuit/H combinations. The test has 104 delays and 136 samples.

The decision threshold is 0.001% of stop time for delays and 100 µV for samples. The first attempt to read the emitter-follower input used the wrong node. It was corrected to a before the sweep. All [references](references.csv) passed the [convergence tests](PLAN.md). The differential pair needed the specified Newton fallback after a time-step failure. The bandpass and five-stage ring took 131072 and 262144 nominal intervals. The other 28 took 65536. No analytic accuracy claim is made from agreement between meshes.

| Method | Estimates | Bar misses | Wrong clear / warning | No decision | Extra accepted points | Extra ngspice wall time |
|---|---:|---:|---:|---:|---:|---:|
| Three grids | 220 | 1 | 0 / 0 | 26 | 1,025,435 | 16.37 s |
| Half TMAX | 240 | 54 | 17 / 2 | 0 | 170,474 | 4.93 s |
| RELTOL ÷ 10 | 240 | 175 | 63 / 3 | 0 | 107,986 | 4.92 s |
| One tight run | 240 | 0 | 0 / 0 | 0 | 1,019,022 | 7.22 s |

For each simple rerun the point decision compares its change with the limit. For coverage the rerun is the reported answer and the absolute change is its uncertainty. For the original answer the half-step change underestimates 209/240 errors. For the **half-step answer** it covers 186/240. The tight run gets H/7, matching the three-grid point budget, and the same refined interpolation. The other two use ordinary linear readout. Wall totals cover ngspice subprocesses including startup, excluding Python parsing. The common original costs 4.80 s. The three-grid decision can abstain. A rerun point decision never abstains here.

On the same 220 answered settings, paired median absolute errors were 1.35 fs and 0.0137 µV for the extrapolation, versus 1.99 fs and 0.346 µV for one tight run. Extrapolation was closer in 175 cases. The tight run's worst paired delay error was smaller, 261 fs versus 482 fs. On this set, prefer one tight run for a quick user-limit decision.

[All measurements](cases.csv) · [All checker misses and abstentions](checker_issues.csv) · [Every method's exceptions](all_issues.csv) · [Aggregate and paired comparisons](summary.csv)

The CSV values use seconds or volts. An empty value means no estimate. Each row's run field is an identifier. The issue log distinguishes an uncovered rerun result, an underestimated original error, incorrect decisions and abstentions. The checker has 20 failed estimates and six additional undecided limits. The extra 170 fs example is documented above. The triples were never retried to turn a refusal into an answer.
