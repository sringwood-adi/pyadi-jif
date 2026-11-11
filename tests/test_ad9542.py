"""Tests for the AD9542 clock chip model."""

import pytest

import adijif


def _solve(ins, outs):
    clk = adijif.ad9542(solver="CPLEX")
    clk.set_requested_clocks(ins, outs)
    clk.solve()
    return clk, clk.get_config()


@pytest.mark.parametrize("out_freq", [int(30.72e6), int(122.88e6), int(500e6)])
def test_ad9542_channel0(out_freq):
    _, cfg = _solve([(0, int(10e6))], [(0, out_freq)])
    pll = cfg["PLL0"]
    assert 2424e6 <= pll["vco_hz"] <= 3232e6
    assert pll["dist_hz"] / cfg["q0"] == out_freq
    assert pll["vco_hz"] == 10e6 / cfg["r0"] * pll["n0_profile_0"]
    assert 1 <= 10e6 / cfg["r0"] <= 200e3
    dco = 10e6 / cfg["r0"] * pll["n_dpll0_profile_0"]
    assert 162e6 <= dco <= 350e6


def test_ad9542_channel1():
    _, cfg = _solve([(2, int(25e6))], [(6, int(156.25e6))])
    assert 3232e6 <= cfg["PLL1"]["vco_hz"] <= 4040e6
    assert cfg["PLL1"]["dist_hz"] / cfg["q6"] == 156.25e6


@pytest.mark.parametrize(
    "ins, outs",
    [
        ([(0, 1000)], [(0, int(100e6))]),
        ([(0, int(800e6))], [(0, int(100e6))]),
        ([(4, int(10e6))], [(0, int(100e6))]),
        ([(0, int(10e6))], [(0, int(600e6))]),
        ([(0, int(10e6))], [(10, int(100e6))]),
    ],
)
def test_ad9542_rejects_out_of_range(ins, outs):
    with pytest.raises(Exception):
        adijif.ad9542(solver="CPLEX").set_requested_clocks(ins, outs)


def test_ad9542_registry_and_draw():
    assert adijif.AD9542 is adijif.ad9542
    clk, _ = _solve([(0, int(10e6))], [(0, int(250e6))])
    pytest.importorskip("d2")
    s = clk.draw()
    assert "AD9542" in s and "AD9545" not in s
