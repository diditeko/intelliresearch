"""
Unit tests for src/tools/calculator.py

CalculatorTool is entirely pure (no external deps), so no mocking needed.
"""

import math
import pytest

from src.tools.calculator import CalculatorTool


@pytest.fixture
def calc():
    return CalculatorTool()


# ---------------------------------------------------------------------------
# Tool properties
# ---------------------------------------------------------------------------

class TestCalculatorProperties:
    def test_name(self, calc):
        assert calc.name == "calculator"

    def test_always_available(self, calc):
        assert calc.available is True


# ---------------------------------------------------------------------------
# Arithmetic operations
# ---------------------------------------------------------------------------

class TestArithmetic:
    def test_add(self, calc):
        result = calc.invoke({"operation": "add", "a": 10, "b": 5})
        assert result["result"] == 15
        assert result["success"] is True

    def test_subtract(self, calc):
        result = calc.invoke({"operation": "subtract", "a": 10, "b": 3})
        assert result["result"] == 7

    def test_multiply(self, calc):
        result = calc.invoke({"operation": "multiply", "a": 4, "b": 7})
        assert result["result"] == 28

    def test_divide(self, calc):
        result = calc.invoke({"operation": "divide", "a": 20, "b": 4})
        assert result["result"] == 5.0

    def test_divide_by_zero(self, calc):
        result = calc.invoke({"operation": "divide", "a": 10, "b": 0})
        assert result["success"] is False
        assert "zero" in result["error"].lower()

    def test_float_arithmetic(self, calc):
        result = calc.invoke({"operation": "add", "a": 1.5, "b": 2.3})
        assert abs(result["result"] - 3.8) < 1e-9


# ---------------------------------------------------------------------------
# Percentage operations
# ---------------------------------------------------------------------------

class TestPercentage:
    def test_percentage(self, calc):
        result = calc.invoke({"operation": "percentage", "part": 25, "total": 100})
        assert result["result"] == 25.0

    def test_percentage_change_positive(self, calc):
        result = calc.invoke({"operation": "percentage_change", "old": 100, "new": 125})
        assert result["result"] == pytest.approx(25.0)

    def test_percentage_change_negative(self, calc):
        result = calc.invoke({"operation": "percentage_change", "old": 200, "new": 150})
        assert result["result"] == pytest.approx(-25.0)

    def test_percentage_change_zero_old(self, calc):
        result = calc.invoke({"operation": "percentage_change", "old": 0, "new": 50})
        assert result["success"] is False

    def test_percentage_zero_part(self, calc):
        result = calc.invoke({"operation": "percentage", "part": 0, "total": 100})
        assert result["result"] == 0.0


# ---------------------------------------------------------------------------
# CAGR
# ---------------------------------------------------------------------------

class TestCAGR:
    def test_cagr_basic(self, calc):
        # $100 grows to $121 in 2 years → CAGR = 10%
        result = calc.invoke({"operation": "cagr", "start": 100, "end": 121, "years": 2})
        assert result["success"] is True
        assert abs(result["result"] - 10.0) < 0.01

    def test_cagr_zero_start_raises(self, calc):
        result = calc.invoke({"operation": "cagr", "start": 0, "end": 121, "years": 2})
        assert result["success"] is False

    def test_cagr_zero_years_raises(self, calc):
        result = calc.invoke({"operation": "cagr", "start": 100, "end": 121, "years": 0})
        assert result["success"] is False

    def test_cagr_negative_growth(self, calc):
        result = calc.invoke({"operation": "cagr", "start": 100, "end": 50, "years": 1})
        assert result["success"] is True
        assert result["result"] < 0


# ---------------------------------------------------------------------------
# ROI
# ---------------------------------------------------------------------------

class TestROI:
    # Formula: ((gain - cost) / cost) * 100
    def test_roi_positive(self, calc):
        # gain=150, cost=100 → ((150-100)/100)*100 = 50%
        result = calc.invoke({"operation": "roi", "gain": 150, "cost": 100})
        assert result["result"] == pytest.approx(50.0)

    def test_roi_zero_cost(self, calc):
        result = calc.invoke({"operation": "roi", "gain": 50, "cost": 0})
        assert result["success"] is False

    def test_roi_negative(self, calc):
        # gain=80, cost=100 → ((80-100)/100)*100 = -20%
        result = calc.invoke({"operation": "roi", "gain": 80, "cost": 100})
        assert result["result"] == pytest.approx(-20.0)


# ---------------------------------------------------------------------------
# Descriptive stats
# ---------------------------------------------------------------------------

class TestStats:
    # Stats are nested: result["result"]["mean"] etc.
    VALUES = [10, 20, 30, 40, 50]

    def test_mean(self, calc):
        result = calc.invoke({"operation": "stats", "values": self.VALUES})
        assert result["success"] is True
        assert result["result"]["mean"] == pytest.approx(30.0)

    def test_median(self, calc):
        result = calc.invoke({"operation": "stats", "values": self.VALUES})
        assert result["result"]["median"] == pytest.approx(30.0)

    def test_min_max(self, calc):
        result = calc.invoke({"operation": "stats", "values": self.VALUES})
        assert result["result"]["min"] == 10
        assert result["result"]["max"] == 50

    def test_std_dev(self, calc):
        result = calc.invoke({"operation": "stats", "values": self.VALUES})
        assert "std_dev" in result["result"]

    def test_empty_list(self, calc):
        result = calc.invoke({"operation": "stats", "values": []})
        assert result["success"] is False

    def test_single_value(self, calc):
        result = calc.invoke({"operation": "stats", "values": [42]})
        assert result["success"] is True
        assert result["result"]["mean"] == 42


# ---------------------------------------------------------------------------
# Growth rate
# ---------------------------------------------------------------------------

class TestGrowthRate:
    # result["result"] is a list of period dicts: [{period, from_value, to_value, growth_rate_pct}]
    def test_growth_rate(self, calc):
        result = calc.invoke({"operation": "growth_rate", "values": [100, 110, 121]})
        assert result["success"] is True
        rates = result["result"]
        assert len(rates) == 2
        assert all(abs(r["growth_rate_pct"] - 10.0) < 0.01 for r in rates)

    def test_single_value_no_rate(self, calc):
        result = calc.invoke({"operation": "growth_rate", "values": [100]})
        assert result["success"] is False


# ---------------------------------------------------------------------------
# Expression evaluation
# ---------------------------------------------------------------------------

class TestExpressionEval:
    def test_simple_expression(self, calc):
        result = calc.invoke({"expression": "2 + 2 * 3"})
        assert result["result"] == 8
        assert result["success"] is True

    def test_math_function(self, calc):
        result = calc.invoke({"expression": "sqrt(16)"})
        assert result["result"] == pytest.approx(4.0)

    def test_pi(self, calc):
        result = calc.invoke({"expression": "pi * 2"})
        assert result["result"] == pytest.approx(math.pi * 2)

    def test_float_result(self, calc):
        result = calc.invoke({"expression": "10 / 3"})
        assert abs(result["result"] - 3.333) < 0.001

    def test_dangerous_expression_blocked(self, calc):
        # __import__ or os should be blocked
        result = calc.invoke({"expression": "__import__('os').system('echo x')"})
        assert result["success"] is False

    def test_empty_expression(self, calc):
        result = calc.invoke({"expression": ""})
        assert result["success"] is False

    def test_invalid_expression(self, calc):
        result = calc.invoke({"expression": "2 ++ 3 *** bad"})
        assert result["success"] is False


# ---------------------------------------------------------------------------
# Unknown operation
# ---------------------------------------------------------------------------

class TestUnknownOperation:
    def test_unknown_op_returns_error(self, calc):
        result = calc.invoke({"operation": "quantum_leap"})
        assert result["success"] is False
        assert "error" in result
