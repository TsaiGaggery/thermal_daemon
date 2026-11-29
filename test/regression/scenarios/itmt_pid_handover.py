"""ITMT PID with BackstopOffset 0, two sensors on one PL1: while one is
above its trip, the other one clearing must not raise PL1.

PPCC: PL1 10-35 W. ITMT entries at 60 C: SEN2 -> PL1 down to 25 W,
SEN3 -> down to 15 W, so SEN3 controls PL1 while both are active.

  1. SEN2 and SEN3 65 C: PL1 cut to 30 W or less.
  2. SEN3 45 C, its trip clears, SEN2 stays at 65 C: for 60 s PL1
     should stay at or below the limit it had when SEN3 cleared.
"""

import time

import gddv
from platforms import ppcc, rapl

PLATFORM = {
    "zones": ["SEN2", "SEN3"],
    "initial_temps": {"SEN2": 45, "SEN3": 45},
    "rapl": rapl(),
    "thermald_args": ["--adaptive"],
    "conf_files": {"itmt-pid.xml": "<ItmtPid><Enable>1</Enable>"
                   "<BackstopOffset>0</BackstopOffset></ItmtPid>"},
    "gddv": {
        "ppcc": {"TCPU.D0": ppcc(10, 35)},
        "apct": [(1, [gddv.cond(gddv.DEFAULT)])],
        "apat": [gddv.action(1, "Itmt", gddv.IETM, "ITMT", "IETM.D0")],
        "itmt": {"IETM.D0": [("\\_SB_.SEN2", 60, 25000, "MAX"),
                             ("\\_SB_.SEN3", 60, 15000, "MAX")]},
        "idsp": [gddv.ITMT_UUID],
    },
}


def run(g):
    g.wait_ready()
    g.wait_until(lambda: g.pl1("mmio") == 35, 30, "initial PL1")
    g.set_temp("SEN2", 65)
    g.set_temp("SEN3", 65)
    g.wait_log("_max:15000000", 15)
    g.wait_until(lambda: g.pl1("mmio") <= 30, 120,
                 lambda: "both hot: PL1 %.3f W" % g.pl1("mmio"))
    limit = g.pl1("mmio")
    g.set_temp("SEN3", 45)
    g.wait_log("Erased  [", 10)
    peak = limit
    end = time.monotonic() + 60
    while time.monotonic() < end:
        peak = max(peak, g.pl1("mmio"))
        time.sleep(0.25)
    g.check(peak <= limit + 0.001,
            "SEN3 cleared, SEN2 5 C over its trip: PL1 rose from %.3f"
            " to %.3f W, %.3f W after 60 s" % (limit, peak, g.pl1("mmio")))
