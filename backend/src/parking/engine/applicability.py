"""Does a rule bind this vehicle? Tri-state: binds, exempt, or eligibility unknown (ask the user)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from parking.domain.request import VehicleProfile
from parking.domain.rule import Rule, RuleType


class Binding(StrEnum):
    BINDS = "binds"
    EXEMPT = "exempt"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class BindingResult:
    binding: Binding
    reasons: list[str] = field(default_factory=list)


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def rule_binding(rule: Rule, vehicle: VehicleProfile) -> BindingResult:
    c = rule.conditions

    if c.applies_to_vehicle_categories and vehicle.category not in c.applies_to_vehicle_categories:
        cats = ", ".join(c.applies_to_vehicle_categories)
        return BindingResult(Binding.EXEMPT, [f"applies only to: {cats}"])

    held = {_norm(p) for p in vehicle.permits}
    matching = [p for p in c.exempt_permits if _norm(p) in held]
    if matching:
        return BindingResult(Binding.EXEMPT, [f"vehicle holds permit {matching[0]!r}"])

    if c.customer_only is not None:
        if vehicle.customer_or_guest_of is None:
            return BindingResult(
                Binding.UNKNOWN, [f"restricted to customers/guests of {c.customer_only!r}; status not given"]
            )
        if _norm(vehicle.customer_or_guest_of) == _norm(c.customer_only):
            return BindingResult(Binding.EXEMPT, [f"vehicle is a customer/guest of {c.customer_only!r}"])

    if vehicle.accessible_parking_placard:
        if c.exempt_with_accessible_placard is True:
            return BindingResult(Binding.EXEMPT, ["accessible parking placard exemption"])
        if c.exempt_with_accessible_placard is None and rule.rule_type in _PLACARD_RELEVANT:
            return BindingResult(
                Binding.UNKNOWN, ["accessible placard held; whether it exempts this rule is not established"]
            )

    if rule.location_uncertain is not None:
        return BindingResult(Binding.UNKNOWN, [f"may not apply to your space: {rule.location_uncertain}"])

    return BindingResult(Binding.BINDS)


# Rule types where a placard exemption commonly exists in some jurisdictions; elsewhere it is not asked about.
_PLACARD_RELEVANT = frozenset({RuleType.PAYMENT_REQUIRED, RuleType.MAXIMUM_STAY, RuleType.PERMIT_REQUIRED})

__all__ = ["Binding", "BindingResult", "rule_binding"]
