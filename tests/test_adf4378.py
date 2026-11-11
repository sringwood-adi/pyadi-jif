# flake8: noqa
import pprint

import pytest

import adijif


def _check(cfg, ref_in, out):
    pfd = ref_in * cfg["d"] / cfg["r"]
    vco = pfd * cfg["n"] * cfg["o"]
    assert cfg["rf_out_frequency"] == out
    assert vco == cfg["vco"]
    assert 6.4e9 <= vco <= 12.8e9
    assert 3e6 <= pfd <= 500e6
    assert cfg["o"] in [1, 2, 4, 8]
    assert 2 <= cfg["n"] <= 4095
    if cfg["d"] == 2:
        assert cfg["r"] == 1
        assert ref_in <= 250e6


def test_adf4378_fixed_dividers():
    pll = adijif.adf4378()
    ref_in = int(200e6)
    out = int(12e9)
    pll.n = 60
    pll.d = 1
    pll.r = 1
    pll.o = 1
    pll.set_requested_clocks(ref_in, out)
    pll.solve()
    cfg = pll.get_config()
    pprint.pprint(cfg)
    _check(cfg, ref_in, out)
    assert cfg["n"] == 60
    assert cfg["en_rdblr"] == 0


@pytest.mark.parametrize(
    "ref_in,out",
    [
        (int(100e6), int(3e9)),
        (int(250e6), int(10e9)),
        (int(500e6), int(1.5e9)),
        (int(122.88e6), int(11.79648e9)),
        (int(1000e6), int(800e6)),
    ],
)
def test_adf4378_auto(ref_in, out):
    pll = adijif.adf4378()
    pll.set_requested_clocks(ref_in, out)
    pll.solve()
    cfg = pll.get_config()
    pprint.pprint(cfg)
    _check(cfg, ref_in, out)


def test_adf4378_doubler_bypasses_r():
    pll = adijif.adf4378()
    pll.d = 2
    ref_in = int(100e6)
    out = int(12e9)
    pll.set_requested_clocks(ref_in, out)
    pll.solve()
    cfg = pll.get_config()
    _check(cfg, ref_in, out)
    assert cfg["r"] == 1 and cfg["en_rdblr"] == 1


def test_adf4378_doubler_input_limit():
    pll = adijif.adf4378()
    pll.d = 2
    pll.set_requested_clocks(int(400e6), int(12e9))
    with pytest.raises(Exception):
        pll.solve()


def test_adf4378_sysref_mode_forces_r1():
    pll = adijif.adf4378()
    pll.sysref_mode = True
    pll.d = 1
    ref_in = int(250e6)
    out = int(10e9)
    pll.set_requested_clocks(ref_in, out)
    pll.solve()
    cfg = pll.get_config()
    _check(cfg, ref_in, out)
    assert cfg["r"] == 1


def test_adf4378_out_of_range():
    pll = adijif.adf4378()
    with pytest.raises(AssertionError):
        pll.set_requested_clocks(int(100e6), int(13e9))
    with pytest.raises(AssertionError):
        pll.set_requested_clocks(int(1.1e9), int(10e9))
    with pytest.raises(Exception):
        pll.o = 16
    with pytest.raises(Exception):
        pll.n = 1


@pytest.mark.parametrize(
    "f_pfd, sel, div2, mode, f_rclk",
    [
        (100e6, 1, 0, 0, 50e6),
        (200e6, 1, 0, 1, 100e6),
        (300e6, 0, 1, 0, 75e6),
        (500e6, 0, 1, 1, 125e6),
    ],
)
def test_adf4378_vco_cal_table17(f_pfd, sel, div2, mode, f_rclk):
    c = adijif.adf4378._vco_cal_settings(f_pfd)
    assert (c["cal_ct_sel"], c["dclk_div2"], c["dclk_mode"]) == (sel, div2, mode)
    assert c["dclk_div1"] == 1 and c["f_div_rclk"] == f_rclk


def test_adf4378_register_fields():
    pll = adijif.adf4378()
    pll.d = 1
    pll.r = 2
    pll.set_requested_clocks(int(500e6), int(3e9))
    pll.solve()
    cfg = pll.get_config()
    assert cfg["f_pfd"] == 250e6
    assert cfg["clkout_div"] == {1: 0, 2: 1, 4: 2, 8: 3}[cfg["o"]]
    assert cfg["n_int"] * cfg["o"] * 250e6 == cfg["vco"]
    assert cfg["r_div"] == 2 and cfg["dclk_mode"] == 1


def test_adf4378_sysref_validation():
    pll = adijif.adf4378()
    pll.validate_sysref(500e6, 12.5e6)
    for ref, sr in [(600e6, 10e6), (500e6, 100e6), (300e6, 200e6)]:
        with pytest.raises(Exception):
            pll.validate_sysref(ref, sr)


def test_adf4378_registry_and_draw():
    assert adijif.ADF4378 is adijif.adf4378
    pll = adijif.adf4378()
    pll.set_requested_clocks(int(200e6), int(12e9))
    pll.solve()
    pll.get_config()
    pytest.importorskip("d2")
    s = pll.draw()
    assert "ADF4378" in s and "VCO" in s and "Output Dividers" in s
