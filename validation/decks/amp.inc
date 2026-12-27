* finite single pole op amp, 25 MHz gain bandwidth
.subckt oa plus minus out
Gm 0 a plus minus .01
Rp a 0 1MEG
Cp a 0 63.66p
Eo drv 0 a 0 1
Ro drv out 5
.ends oa
