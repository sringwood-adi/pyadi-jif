"""AD9542 clock chip model."""

from typing import Dict, List

import docplex.cp.expression as exp

from adijif.clocks.ad9545 import ad9545
from adijif.draw import Layout
from adijif.solvers import CpoSolveResult


class ad9542(ad9545):
    """AD9542 quad input, five-output, dual DPLL synchronizer model.

    Reduced feature set of the AD9545 with the same DPLL/APLL core
    (datasheet Rev. 0):

    - 4 references (REFA, REFAA, REFB, REFBB), 2 kHz to 750 MHz
    - DPLL phase detector input 1 Hz to 200 kHz (Table 10)
    - DCO output 162 MHz to 350 MHz (APLL PFD, Table 13)
    - APLL0 VCO 2424 MHz to 3232 MHz, APLL1 VCO 3232 MHz to 4040 MHz
    - VCO divided by 2 then 32-bit Q divider per output
    - Channel 0 drives 6 outputs (OUT0A/AA/B/BB/C/CC, indices 0 to 5),
      Channel 1 drives 4 outputs (OUT1A/AA/B/BB, indices 6 to 9)
    - Output frequency 1 Hz to 500 MHz (Table 8)

    In this model PLLx_rate is the APLL VCO frequency, so the solver
    divider q is the total VCO to output ratio (2 * Q). get_config
    reports the programmed Q register value.
    """

    name = "ad9542"

    PLL_out_min = [2424e6, 3232e6]
    PLL_out_max = [3232e6, 4040e6]

    PLL_in_min = 1
    PLL_in_max = 200000

    APLL_PFD_MIN = int(162e6)
    APLL_PFD_MAX = int(350e6)

    REF_IN_MIN = 2000
    REF_IN_MAX = int(750e6)

    OUT_MIN = 1
    OUT_MAX = int(500e6)

    Q_max = 2 * (2**32 - 1)
    Q_min = 2

    R_max = REF_IN_MAX

    def set_requested_clocks(
        self, ins: List[List[int]], outs: List[List[int]]
    ) -> None:
        """Define necessary clocks to be generated in model.

        Args:
            ins (List[List[int]]): (index, rate) pairs for references 0 to 3
            outs (List[List[int]]): (index, rate) pairs for outputs 0 to 9

        Raises:
            Exception: If a reference or output is out of datasheet range
        """
        for idx, rate in ins:
            if not 0 <= idx <= 3:
                raise Exception("AD9542 reference index must be 0 to 3")
            if not self.REF_IN_MIN <= rate <= self.REF_IN_MAX:
                raise Exception("AD9542 reference must be 2 kHz to 750 MHz")
        for idx, rate in outs:
            if not 0 <= idx <= 9:
                raise Exception("AD9542 output index must be 0 to 9")
            if not self.OUT_MIN <= rate <= self.OUT_MAX:
                raise Exception("AD9542 output must be 1 Hz to 500 MHz")

        super().set_requested_clocks(ins, outs)

        for i in range(0, 10):
            if self.out_freqs[i] != 0:
                q_reg = exp.integer_var(1, 2**32 - 1, "q_reg" + str(i))
                self.config["q_reg" + str(i)] = q_reg
                self._add_equation([self.config["q" + str(i)] == 2 * q_reg])

    def get_config(self, solution: CpoSolveResult = None) -> Dict:
        """Extract configurations from solver results.

        Args:
            solution (CpoSolveResult): CPlex solution. Only needed for CPlex solver

        Returns:
            Dict: Dividers and rates; qN is the Q register value and PLLx
                vco_hz / dist_hz give the APLL VCO and VCO/2 rates
        """
        config = dict(super().get_config(solution))
        for i in range(0, 10):
            if self.out_freqs[i] != 0:
                config["q" + str(i)] = config["q" + str(i)] // 2
        for i in range(0, 2):
            if "rate_hz" in config["PLL" + str(i)]:
                pll = dict(config["PLL" + str(i)])
                pll["vco_hz"] = pll["rate_hz"]
                pll["dist_hz"] = pll["rate_hz"] / 2
                config["PLL" + str(i)] = pll
        return self._cache_config(config)

    def draw(self, lo: Layout = None) -> str:
        """Draw clock tree diagram for AD9542.

        Args:
            lo: Layout for drawing

        Returns:
            str: SVG diagram string
        """
        return super().draw(lo).replace("AD9545", "AD9542")
