"""Verification of monetary claims before a decision is saved."""

import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from spendguard.calculations import CALCULATION_TOOLS, CalculationResult
from spendguard.codex_runtime import CodexRuntimeError


def verify_calculation_trace(calls: list[dict]) -> int:
    """Recompute recorded MCP values before exposing a monetary answer."""

    checked = 0
    for call in calls:
        if call.get("tool") not in CALCULATION_TOOLS or call.get("status") != "completed":
            continue
        arguments = call.get("arguments") or {}
        actual_data = call.get("result")
        try:
            input_model, calculator = CALCULATION_TOOLS[call["tool"]]
            expected = calculator(input_model.model_validate(arguments["data"]))
            actual = CalculationResult.model_validate(actual_data)
        except (KeyError, TypeError, ValidationError, ArithmeticError) as error:
            raise CodexRuntimeError("Calculation result could not be verified.") from error
        try:
            result_matches = set(expected.result) == set(actual.result) and all(
                Decimal(str(actual.result[key])) == value if isinstance(value, Decimal)
                else actual.result[key] == value
                for key, value in expected.result.items()
            )
            intermediate_matches = set(expected.intermediate) == set(actual.intermediate) and all(
                Decimal(str(actual.intermediate[key])) == value
                for key, value in expected.intermediate.items()
            )
        except (InvalidOperation, ValueError) as error:
            raise CodexRuntimeError("Calculation result could not be verified.") from error
        if not result_matches or not intermediate_matches:
            raise CodexRuntimeError("Calculation result did not match deterministic inputs.")
        checked += 1
    return checked


def align_cashflow_claim(answer: str, composition: dict | None) -> tuple[str, bool]:
    """Replace a contradictory net-balance sentence with exact code arithmetic."""

    if not composition or "cashflow_after_fixed_expenses" not in composition:
        return answer, False
    expected = Decimal(str(composition["cashflow_after_fixed_expenses"]))
    pattern = re.compile(
        r"(?:내고 나면|지불하고 나면|지출 후|제외하면|빼면)[^.!?\n]{0,80}?([+-]?\d[\d,]*)\s*원"
    )
    sentences = re.split(r"(?<=[.!?])(?=\s|$)", answer)
    corrected = False
    for index, sentence in enumerate(sentences):
        match = pattern.search(sentence)
        if not match:
            continue
        claimed = Decimal(match[1].replace(",", ""))
        tail = sentence[match.end():]
        polarity_wrong = (expected < 0 and "남" in tail) or (expected > 0 and "부족" in tail)
        if claimed == abs(expected) and not polarity_wrong:
            continue
        amount = f"{abs(expected):,.0f}원"
        outcome = f"{amount}이 부족합니다." if expected < 0 else f"{amount}이 남습니다."
        leading = sentence[:len(sentence) - len(sentence.lstrip())]
        sentences[index] = leading + "현재 현금과 예정 수입에서 예정 고정지출을 빼면 " + outcome
        corrected = True
    return "".join(sentences), corrected
