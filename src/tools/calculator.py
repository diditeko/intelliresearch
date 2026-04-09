"""
Calculator Tool - Safe math, statistical, and financial calculations

Provides arithmetic, percentage, statistical, and financial operations
for the Analyst Agent without relying on LLM for number crunching.

Usage:
    calc = CalculatorTool()
    result = calc.invoke({"operation": "percentage_change", "old": 100, "new": 125})
    result = calc.invoke({"operation": "stats", "values": [10, 20, 30, 40, 50]})
    result = calc.invoke({"expression": "2500 * 0.15 + 300"})
"""

import math
import logging
from typing import Dict, List, Any, Optional, Union

logger = logging.getLogger(__name__)

Number = Union[int, float]

# Whitelist of safe names for expression evaluation
_SAFE_NAMES = {
    name: getattr(math, name)
    for name in dir(math)
    if not name.startswith("_")
}
_SAFE_NAMES.update({"abs": abs, "round": round, "min": min, "max": max, "sum": sum})


class CalculatorTool:
    """
    Safe calculator for numeric operations.

    Supported operations (via invoke):
    - expression        : evaluate a math expression string
    - add / subtract / multiply / divide
    - percentage        : (part / total) * 100
    - percentage_change : ((new - old) / old) * 100
    - cagr              : compound annual growth rate
    - roi               : return on investment
    - stats             : descriptive statistics for a list of values
    - growth_rate       : period-over-period growth rates
    """

    name = "calculator"

    def __init__(self):
        logger.info("CalculatorTool initialized")

    @property
    def available(self) -> bool:
        return True

    # ------------------------------------------------------------------ #
    # PUBLIC INTERFACE
    # ------------------------------------------------------------------ #

    def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a calculation.

        Args:
            input_data: Dict with "operation" (or "expression") and operands

        Returns:
            Dict with result and metadata
        """
        try:
            # Expression mode
            if "expression" in input_data:
                return self._eval_expression(input_data["expression"])

            operation = input_data.get("operation", "").lower().replace("-", "_")

            dispatch = {
                "add": self._add,
                "subtract": self._subtract,
                "multiply": self._multiply,
                "divide": self._divide,
                "percentage": self._percentage,
                "percentage_change": self._percentage_change,
                "cagr": self._cagr,
                "roi": self._roi,
                "stats": self._stats,
                "growth_rate": self._growth_rate,
            }

            if operation not in dispatch:
                return self._error(
                    f"Unknown operation '{operation}'. Available: {list(dispatch)}"
                )

            return dispatch[operation](input_data)

        except Exception as e:
            logger.error(f"Calculator error: {e}")
            return self._error(str(e))

    # ------------------------------------------------------------------ #
    # BASIC ARITHMETIC
    # ------------------------------------------------------------------ #

    def _add(self, data: Dict) -> Dict:
        a, b = self._get_ab(data)
        return self._ok(a + b, f"{a} + {b}")

    def _subtract(self, data: Dict) -> Dict:
        a, b = self._get_ab(data)
        return self._ok(a - b, f"{a} - {b}")

    def _multiply(self, data: Dict) -> Dict:
        a, b = self._get_ab(data)
        return self._ok(a * b, f"{a} × {b}")

    def _divide(self, data: Dict) -> Dict:
        a, b = self._get_ab(data)
        if b == 0:
            return self._error("Division by zero")
        return self._ok(a / b, f"{a} ÷ {b}")

    # ------------------------------------------------------------------ #
    # PERCENTAGE OPERATIONS
    # ------------------------------------------------------------------ #

    def _percentage(self, data: Dict) -> Dict:
        """(part / total) * 100"""
        part = float(data.get("part", data.get("value", 0)))
        total = float(data.get("total", 1))
        if total == 0:
            return self._error("Total cannot be zero")
        result = (part / total) * 100
        return self._ok(round(result, 4), f"({part} / {total}) × 100", unit="%")

    def _percentage_change(self, data: Dict) -> Dict:
        """((new - old) / |old|) * 100"""
        old = float(data.get("old", data.get("from", 0)))
        new = float(data.get("new", data.get("to", 0)))
        if old == 0:
            return self._error("Old value cannot be zero")
        result = ((new - old) / abs(old)) * 100
        direction = "increase" if result >= 0 else "decrease"
        return self._ok(
            round(result, 4),
            f"((({new} - {old}) / |{old}|) × 100",
            unit="%",
            extra={"direction": direction, "absolute_change": round(new - old, 4)},
        )

    # ------------------------------------------------------------------ #
    # FINANCIAL CALCULATIONS
    # ------------------------------------------------------------------ #

    def _cagr(self, data: Dict) -> Dict:
        """Compound Annual Growth Rate: (end/start)^(1/years) - 1"""
        start = float(data.get("start", data.get("beginning_value", 0)))
        end = float(data.get("end", data.get("ending_value", 0)))
        years = float(data.get("years", data.get("periods", 1)))

        if start <= 0:
            return self._error("Start value must be positive")
        if years <= 0:
            return self._error("Years must be positive")

        result = (end / start) ** (1 / years) - 1
        return self._ok(
            round(result * 100, 4),
            f"(({end}/{start})^(1/{years})) - 1",
            unit="%",
            extra={"decimal": round(result, 6)},
        )

    def _roi(self, data: Dict) -> Dict:
        """Return on Investment: ((gain - cost) / cost) * 100"""
        gain = float(data.get("gain", data.get("return", data.get("final_value", 0))))
        cost = float(data.get("cost", data.get("investment", data.get("initial_value", 1))))
        if cost == 0:
            return self._error("Cost/investment cannot be zero")
        result = ((gain - cost) / cost) * 100
        return self._ok(
            round(result, 4),
            f"(({gain} - {cost}) / {cost}) × 100",
            unit="%",
            extra={"net_gain": round(gain - cost, 4)},
        )

    # ------------------------------------------------------------------ #
    # STATISTICAL OPERATIONS
    # ------------------------------------------------------------------ #

    def _stats(self, data: Dict) -> Dict:
        """Descriptive statistics for a list of values"""
        values = data.get("values", [])
        if not values:
            return self._error("No values provided")

        nums = [float(v) for v in values if v is not None]
        if not nums:
            return self._error("No numeric values found")

        n = len(nums)
        mean = sum(nums) / n
        sorted_nums = sorted(nums)

        # Median
        mid = n // 2
        median = sorted_nums[mid] if n % 2 else (sorted_nums[mid - 1] + sorted_nums[mid]) / 2

        # Variance & std dev
        variance = sum((x - mean) ** 2 for x in nums) / n
        std_dev = math.sqrt(variance)

        # Sample std dev
        sample_std = math.sqrt(sum((x - mean) ** 2 for x in nums) / (n - 1)) if n > 1 else 0

        result = {
            "count": n,
            "mean": round(mean, 4),
            "median": round(median, 4),
            "min": round(min(nums), 4),
            "max": round(max(nums), 4),
            "range": round(max(nums) - min(nums), 4),
            "std_dev": round(std_dev, 4),
            "sample_std_dev": round(sample_std, 4),
            "variance": round(variance, 4),
            "sum": round(sum(nums), 4),
        }

        return {
            "operation": "stats",
            "result": result,
            "success": True,
        }

    def _growth_rate(self, data: Dict) -> Dict:
        """Period-over-period growth rates from a list of values"""
        values = data.get("values", [])
        labels = data.get("labels", [])

        if len(values) < 2:
            return self._error("At least 2 values required for growth rate")

        nums = [float(v) for v in values]
        rates = []

        for i in range(1, len(nums)):
            prev = nums[i - 1]
            curr = nums[i]
            if prev == 0:
                rate = None
            else:
                rate = round(((curr - prev) / abs(prev)) * 100, 4)

            entry = {"period": i, "from_value": prev, "to_value": curr, "growth_rate_pct": rate}
            if labels and i < len(labels):
                entry["label"] = labels[i]
            rates.append(entry)

        valid_rates = [r["growth_rate_pct"] for r in rates if r["growth_rate_pct"] is not None]
        avg_growth = round(sum(valid_rates) / len(valid_rates), 4) if valid_rates else None

        return {
            "operation": "growth_rate",
            "result": rates,
            "average_growth_rate_pct": avg_growth,
            "success": True,
        }

    # ------------------------------------------------------------------ #
    # EXPRESSION EVALUATION
    # ------------------------------------------------------------------ #

    def _eval_expression(self, expression: str) -> Dict:
        """Safely evaluate a math expression string"""
        try:
            # Only allow whitelisted names — no builtins, no __
            if "__" in expression:
                return self._error("Invalid expression: '__' not allowed")

            result = eval(  # noqa: S307
                expression,
                {"__builtins__": {}},
                _SAFE_NAMES,
            )
            return self._ok(result, expression)
        except ZeroDivisionError:
            return self._error("Division by zero in expression")
        except Exception as e:
            return self._error(f"Expression evaluation failed: {e}")

    # ------------------------------------------------------------------ #
    # HELPERS
    # ------------------------------------------------------------------ #

    def _get_ab(self, data: Dict):
        a = float(data.get("a", data.get("x", data.get("value1", 0))))
        b = float(data.get("b", data.get("y", data.get("value2", 0))))
        return a, b

    def _ok(
        self,
        result: Any,
        formula: str = "",
        unit: str = "",
        extra: Optional[Dict] = None,
    ) -> Dict:
        out = {
            "operation": "calculate",
            "result": result,
            "formula": formula,
            "success": True,
        }
        if unit:
            out["unit"] = unit
        if extra:
            out.update(extra)
        return out

    def _error(self, message: str) -> Dict:
        logger.warning(f"Calculator error: {message}")
        return {
            "operation": "calculate",
            "result": None,
            "success": False,
            "error": message,
        }


def build_calculator() -> CalculatorTool:
    """Factory function to create a calculator tool."""
    return CalculatorTool()
