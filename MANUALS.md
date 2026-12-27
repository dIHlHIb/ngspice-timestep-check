# Does a smaller maximum step force a finer simulation?

The maximum is a ceiling. The accepted steps may already be below both ceilings. Output points can also be unrelated to internal steps. Only ngspice was run. The other entries are readings of publicly available manuals.

| Simulator | What the controls do | How the trap arises |
|---|---|---|
| [ngspice manual §§11.1.4, 11.3.10](https://ngspice.sourceforge.io/docs/ngspice-manual.pdf) | Explicit TMAX limits the step. The usual implicit cap is the smaller of TSTEP and one fiftieth of the saved time span. INTERP resamples the saved data. | Adaptive steps may never hit either cap. INTERP could fake a doubling. The script refuses that option, leaves TSTEP alone and checks unresampled data. |
| [LTspice Help, .TRAN](https://ltwiki.org/LTspiceHelp/LTspiceHelp/_TRAN_Do_a_non_linear_transient_analysis.htm) | Tstep concerns plotting and initialization. dTmax caps integration steps. Waveforms may be compressed. | Halving a plotting increment or a nonbinding dTmax does not force twice the accepted steps. Compressed point counts alone cannot verify them. |
| [Xyce Reference Guide 7.9, .TRAN, pp. 161–162](https://xyce.sandia.gov/files/xyce/Xyce_Reference_Guide_7.9.pdf#page=162) | The first value helps choose the initial step. The fourth is a step ceiling. Time stepping adapts to activity and breakpoints. | Neither halving the initial guess nor lowering an inactive ceiling requires doubling the mesh. |
| [SIMetrix Simulator Reference 8.4, .TRAN](https://help.simetrix.co.uk/8.4/simetrix/simulator_reference/topics/commandreference_dot_tran.htm) | tstep concerns tabular output and some stimulus defaults. tmaxstep caps automatic stepping. NORAW can force output times. | A lower cap can be inactive. Changing tstep can change the stimulus, complicating self-comparison. |

The observations apply to documented semantics. No cross-simulator performance or accuracy result follows. The large TRTOL used here is a way to make the requested cap influential in ngspice. It can also suppress useful error control. It is used only in the check runs. Step shortening at breakpoints and Newton recovery is possible, which is why the script inspects actual time increments as well as counts.
