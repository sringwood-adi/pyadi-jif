"""ADF4378 Microwave Wideband Synthesizer with Integrated VCO model."""

from typing import Dict, List, Union

from docplex.cp.modeler import if_then
from docplex.cp.solution import CpoSolveResult  # type: ignore

from adijif.draw import Layout
from adijif.plls.adf4382 import adf4382_drawer
from adijif.plls.pll import pll
from adijif.solvers import CpoExpr, GK_Intermediate


class adf4378_drawer(adf4382_drawer):
    """ADF4378 diagram drawer.

    Same topology as the ADF4382 (D, R, PFD, CP, LF, VCO, N, O).
    """

    def _init_diagram(self) -> None:
        """Initialize diagram with PLL block."""
        super()._init_diagram()
        self.ic_diagram_node.name = "ADF4378"

    def draw(self, lo: Layout = None) -> Union[str, Layout]:
        """Draw diagram with configuration.

        Args:
            lo (Layout): Diagram layout object

        Returns:
            Layout: Diagram layout object
        """
        if lo is None:
            if not self._last_config:
                raise Exception("No solution to draw. Must call solve first")
            lo = Layout("ADF4378 Diagram", theme=self.diagram_theme)
        return super().draw(lo)


class adf4378(pll, adf4378_drawer):
    """ADF4378 integer-N PLL model.

    Frequency plan (datasheet Rev. A, Output Frequency section):

    - EN_RDBLR = 0: f_PFD = f_REF / R  (Eq. 2)
    - EN_RDBLR = 1: f_PFD = f_REF * 2, R bypassed  (Eq. 7, Table 11)
    - f_VCO = f_PFD * N * O  (Eq. 3, O is inside the loop)
    - f_OUT = f_VCO / O  (Eq. 4), f_STEP = f_PFD  (Eq. 5)

    Limits (Table 1): f_REF 10 MHz to 1000 MHz (500 MHz with SYSREF),
    doubler input 10 MHz to 250 MHz, f_PFD 3 MHz to 500 MHz,
    f_VCO 6.4 GHz to 12.8 GHz, f_OUT 0.8 GHz to 12.8 GHz, R 1 to 63
    (1 with SYSREF), N 2 to 4095, O 1/2/4/8, SYSREF in/out DC to 125 MHz
    with f_REF / f_SR_IN an even integer.

    https://www.analog.com/media/en/technical-documentation/data-sheets/adf4378.pdf
    """

    name = "adf4378"

    """Reference input range (non-SYSREF applications)"""
    input_freq_min = int(10e6)
    input_freq_max = int(1000e6)

    """Input reference doubler range (EN_RDBLR = 1)"""
    freq_doubler_input_min = int(10e6)
    freq_doubler_input_max = int(250e6)

    """PFD frequency range"""
    pfd_freq_min = int(3e6)
    pfd_freq_max = int(500e6)

    vco_freq_min = int(6.4e9)
    vco_freq_max = int(12.8e9)

    """Clock output range"""
    out_freq_min = int(800e6)
    out_freq_max = int(12.8e9)

    """SYSREF input range (SR_INP/SR_INN)"""
    sysref_freq_min = 0
    sysref_freq_max = int(125e6)

    """VCO calibration clock (f_DIV_RCLK) limit"""
    vco_cal_freq_max = int(125e6)

    """Charge pump current range (CP_I = 0 to 15), amps"""
    cp_current_min = 0.79e-3
    cp_current_max = 11.1e-3

    _clkout_div_codes = {1: 0, 2: 1, 4: 2, 8: 3}

    _d = [1, 2]
    d_available = [1, 2]

    @property
    def d(self) -> Union[int, List[int]]:
        """REF-in doubler.

        Valid values are 1,2. When 2, R is forced to 1.

        Returns:
            int: Current allowable setting
        """
        return self._d

    @d.setter
    def d(self, value: Union[int, List[int]]) -> None:
        """REF-in doubler.

        Valid values are 1,2. When 2, R is forced to 1.

        Args:
            value (int, list[int]): Current allowable setting

        """
        self._check_in_range(value, self.d_available, "d")
        self._d = self._own_selection(value)

    _r = [*range(1, 63 + 1)]
    r_available = [*range(1, 63 + 1)]

    @property
    def r(self) -> Union[int, List[int]]:
        """Reference divider.

        Valid values are 1->63. Must be 1 for SYSREF applications.

        Returns:
            int: Current allowable setting
        """
        return self._r

    @r.setter
    def r(self, value: Union[int, List[int]]) -> None:
        """Reference divider.

        Valid values are 1->63. Must be 1 for SYSREF applications.

        Args:
            value (int, list[int]): Current allowable setting

        """
        self._check_in_range(value, self.r_available, "r")
        self._r = self._own_selection(value)

    _o = [1, 2, 4, 8]
    o_available = [1, 2, 4, 8]

    @property
    def o(self) -> Union[int, List[int]]:
        """Clock output divider (CLKOUT_DIV).

        Valid dividers are 1,2,4,8

        Returns:
            int: Current allowable dividers
        """
        return self._o

    @o.setter
    def o(self, value: Union[int, List[int]]) -> None:
        """Clock output divider (CLKOUT_DIV).

        Valid dividers are 1,2,4,8

        Args:
            value (int, list[int]): Allowable values for divider

        """
        self._check_in_range(value, self.o_available, "o")
        self._o = self._own_selection(value)

    _n = [*range(2, 4095 + 1)]
    n_available = [*range(2, 4095 + 1)]

    @property
    def n(self) -> Union[int, List[int]]:
        """Feedback divider (N_INT).

        Valid dividers are 2->4095

        Returns:
            int: Current allowable dividers
        """
        return self._n

    @n.setter
    def n(self, value: Union[int, List[int]]) -> None:
        """Feedback divider (N_INT).

        Valid dividers are 2->4095

        Args:
            value (int, list[int]): Allowable values for divider

        """
        self._check_in_range(value, self.n_available, "n")
        self._n = self._own_selection(value)

    _sysref_mode = False

    @property
    def sysref_mode(self) -> bool:
        """SYSREF retimer in use.

        When True, R is limited to 1 and reference input max is 500 MHz.

        Returns:
            bool: True if SYSREF retiming is used
        """
        return self._sysref_mode

    @sysref_mode.setter
    def sysref_mode(self, value: bool) -> None:
        """SYSREF retimer in use.

        Args:
            value (bool): True if SYSREF retiming is used
        """
        self._check_in_range(value, [True, False], "sysref_mode")
        self._sysref_mode = value

    def get_config(self, solution: CpoSolveResult = None) -> Dict:
        """Extract configurations from solver results.

        Args:
            solution (CpoSolveResult): CPlex solution. Only needed for CPlex solver

        Returns:
            Dict: Dictionary of clocking rates and dividers for configuration

        Raises:
            Exception: If solver is not called first
        """
        if not self._clk_names:
            raise Exception(
                "set_requested_clocks must be called before get_config"
            )

        if solution:
            self._solution = solution

        config: Dict = {
            "d": self._get_val(self.config["d"]),
            "o": self._get_val(self.config["o"]),
            "r": self._get_val(self.config["r"]),
            "mode": "integer",
        }
        config["n"] = (
            self._solution.get_kpis()["n"]
            if isinstance(self._n, list) and len(self._n) > 1
            else self._get_val(self.config["n"])
        )
        config["en_rdblr"] = 1 if config["d"] == 2 else 0

        kpis = self._solution.get_kpis()
        vco = kpis["vco"] if "vco" in kpis else self.config["vco"]
        config["vco"] = vco
        config["rf_out_frequency"] = vco / config["o"]
        config["f_pfd"] = vco / (config["n"] * config["o"])
        config["n_int"] = config["n"]
        config["r_div"] = 0 if config["d"] == 2 else config["r"]
        config["clkout_div"] = self._clkout_div_codes[config["o"]]
        config.update(self._vco_cal_settings(config["f_pfd"]))

        config["output_clocks"] = {
            clk: {"rate": config["rf_out_frequency"], "divider": config["o"]}
            for clk in self._clk_names
        }

        return self._cache_config(config)

    @staticmethod
    def _vco_cal_settings(f_pfd: float) -> Dict:
        """VCO calibration clock setup from datasheet Table 17.

        Args:
            f_pfd (float): PFD frequency in hertz

        Returns:
            Dict: CAL_CT_SEL, DCLK_DIV1, DCLK_DIV2, DCLK_MODE and f_DIV_RCLK
        """
        if f_pfd <= 160e6:
            sel, div2, mode, div = 1, 0, 0, 2
        elif f_pfd <= 250e6:
            sel, div2, mode, div = 1, 0, 1, 2
        elif f_pfd <= 320e6:
            sel, div2, mode, div = 0, 1, 0, 4
        else:
            sel, div2, mode, div = 0, 1, 1, 4
        return {
            "cal_ct_sel": sel,
            "dclk_div1": 1,
            "dclk_div2": div2,
            "dclk_mode": mode,
            "f_div_rclk": f_pfd / div,
        }

    def validate_sysref(self, ref_in: float, sysref_in: float) -> None:
        """Check SYSREF input against datasheet Table 1 requirements.

        Args:
            ref_in (float): Reference input frequency in hertz
            sysref_in (float): SYSREF input frequency in hertz

        Raises:
            Exception: If SYSREF input violates part limits
        """
        if not self.sysref_freq_min < sysref_in <= self.sysref_freq_max:
            raise Exception("SYSREF input frequency out of range")
        if ref_in > 500e6:
            raise Exception("Reference input must be <= 500 MHz with SYSREF")
        ratio = ref_in / sysref_in
        if ratio != int(ratio) or int(ratio) % 2:
            raise Exception("f_REF / f_SR_IN must be an even integer")

    def _setup_solver_constraints(
        self, input_ref: Union[int, float, CpoExpr, GK_Intermediate]
    ) -> None:
        """Apply constraints to solver model.

        Args:
            input_ref (int, float, CpoExpr, GK_Intermediate): Input reference
                frequency in hertz. Can also be range or arb_source type.

        Raises:
            NotImplementedError: If solver is not CPLEX
        """
        self.config = {}

        if self.solver != "CPLEX":
            raise NotImplementedError("Only CPLEX solver is supported")

        expr_types = tuple(filter(None, [int, float, CpoExpr, GK_Intermediate]))
        if not isinstance(input_ref, expr_types):
            input_ref_result = input_ref(self.model)  # type: ignore
            if isinstance(input_ref_result, dict):
                self.config["input_ref_set"] = input_ref_result
                input_ref = self.config["input_ref_set"]["range"]
            else:
                input_ref = input_ref_result
        self.input_ref = input_ref

        self.config["d"] = self._convert_input(self.d, name="d")
        r_opts = 1 if self._sysref_mode else self.r
        self.config["r"] = self._convert_input(r_opts, name="r")
        self.config["o"] = self._convert_input(self.o, name="o")
        self.config["n"] = self._convert_input(self.n, name="n")

        if isinstance(self._n, list) and len(self._n) > 1:
            self.model.add_kpi(self.config["n"], "n")

        self.config["f_pfd"] = self._add_intermediate(
            input_ref * self.config["d"] / self.config["r"]
        )
        self.config["vco"] = self._add_intermediate(
            self.config["f_pfd"] * self.config["n"] * self.config["o"]
        )
        if isinstance(self.config["vco"], CpoExpr):
            self.model.add_kpi(self.config["vco"], "vco")

        ref_max = int(500e6) if self._sysref_mode else self.input_freq_max
        self._add_equation(
            [
                input_ref >= self.input_freq_min,
                input_ref <= ref_max,
                if_then(self.config["d"] == 2, self.config["r"] == 1),
                if_then(
                    self.config["d"] == 2,
                    input_ref <= self.freq_doubler_input_max,
                ),
                if_then(
                    self.config["d"] == 2,
                    input_ref >= self.freq_doubler_input_min,
                ),
                self.config["f_pfd"] >= self.pfd_freq_min,
                self.config["f_pfd"] <= self.pfd_freq_max,
                self.config["vco"] >= self.vco_freq_min,
                self.config["vco"] <= self.vco_freq_max,
            ]
        )

        self._add_objective(
            1 / self.config["n"], sense="max", tier=1, name="adf4378.n_min"
        )

    def setup_constraints(self, input_ref: int) -> None:
        """Wire solver variables and PLL constraints for the part.

        Args:
            input_ref (int): Reference frequency in hertz, range
                expression, or arb_source callable.
        """
        self._last_config = None
        if isinstance(input_ref, (float, int)):
            assert self.input_freq_max >= input_ref >= self.input_freq_min, (
                "Input frequency out of range"
            )
        self._setup_solver_constraints(input_ref)

    def request_clock_constraint(
        self, clk_name: str
    ) -> Union[int, float, CpoExpr, GK_Intermediate]:
        """Get abstract clock output.

        Args:
            clk_name (str):  Reference clock name

        Returns:
            (int or float or CpoExpr or GK_Intermediate): Abstract
                or concrete clock reference
        """
        if not hasattr(self, "_clk_names"):
            self._clk_names = []
        if clk_name not in self._clk_names:
            self._clk_names.append(clk_name)

        assert "o" in self.config, (
            "_setup must be called first to set PLL internals"
        )

        return self.config["vco"] / self.config["o"]

    def set_requested_clocks(
        self, ref_in: Union[int, float, CpoExpr, GK_Intermediate], out_freq: int
    ) -> None:
        """Define necessary clocks to be generated in model.

        Args:
            ref_in (int, float, CpoExpr, GK_Intermediate): Reference frequency in hertz
            out_freq (int): Required output clock in hertz

        """
        self._last_config = None
        assert self.out_freq_min <= out_freq <= self.out_freq_max, (
            "Output frequency out of range"
        )
        self.setup_constraints(ref_in)
        self._clk_names = ["rf_out"]

        self._add_equation([self.config["o"] * out_freq == self.config["vco"]])
