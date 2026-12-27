# Stepcheck · the TMAX trap in one minute

Halve the maximum time step and the delay can stay **exactly the same and be 60 ps wrong**.

**For a quick yes/no, one tight run is enough:** in our 240 tests it was faster than this script and got every limit decision right. Use Stepcheck when you want a sharper value with an empirical error estimate.

With Python 3.9+ and ngspice on PATH, run this from the folder containing the script.

```sh
python3 stepcheck.py trap.cir 'TRIG v(in) VAL=.5 RISE=1 TARG v(out) VAL=1 RISE=6' --step 4p --limit 3p --half
```

On ngspice 47 the 100 ps and 50 ps caps both give 201 points and 1.103775 ns. The largest accepted step was only 39.34 ps. The 4, 2 and 1 ps grids give 1,263, 2,512 and 5,011 points. Stepcheck returns **1.043417 ± 0.000258 ns** and warns. The closed-form RLC delay is 1.043416465 ns. [Why this happens in other simulators](MANUALS.md)

## Check one measurement

```sh
python3 stepcheck.py trap.cir 'FIND v(out) AT=2.32n' --limit 1m
```

Substitute your own deck and nodes. Delay counts RISE, FALL or CROSS independently from zero. Use positive event numbers and SPICE units. Time is in seconds, samples in volts. Omit `--step` for automatic selection. `--half` adds the ordinary comparison. `--json` shows each grid.

The script runs the original transient, then three nominally fixed trapezoidal grids. It checks actual spacing, both point-count doublings, event identity and convergence before Richardson extrapolation. With `--limit`, WARNING (exit 3) means the whole estimated discrepancy exceeds the limit. WITHIN means the whole discrepancy fits. **CANNOT TELL** (exit 2) means a failed check or an interval straddling the limit. An estimate may still be printed in the latter case. [Exact rule](RULE.md)

## Scope and evidence

Use only decks you trust (some ngspice models can start programs). They must be deterministic, titled text decks with one literal transient from zero and `.end`. R, L, mutual and coupling elements, subcircuits, model cards, relative includes and circuit parameters go to ngspice. Simple control runs work. The script refuses unsupported control logic, `.lib` sections, parameterized transient times, UIC and output interpolation. It runs without user startup files. Only single-node voltages are measured. No package installation is needed. Inline comments (`;`, `$`) are refused. Tested only with ngspice 47 on macOS.

On [240 settings of 30 circuits](validation/RESULTS.md) it returned 220 estimates. **One uncertainty missed**, on a MOS NOR buffer. It declined 20 estimates and six more limit decisions. A different limit on the missed case gives a false WITHIN. The interval is empirical. A pulse much shorter than the steps can be missed by every run. The script then says WITHIN although the answer is completely wrong. 

AI wrote the code, test circuits and documentation. This version has had **no human review**. Do not use it alone for sign-off. MIT licence.
