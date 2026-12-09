"""Versioned, provider-neutral extraction instructions. Bump PROMPT_VERSION on any change; it is stored with
every extraction so results stay reproducible."""

import json

from parking.extraction.schema import SignObservation

PROMPT_VERSION = "sign-extract-v1"

INSTRUCTIONS = """\
You transcribe U.S. parking signs from a photo into JSON matching the provided schema.

Rules:
- Report only what is visible. Never guess hours, days, prices, permits or dates. If part of a panel is
  unreadable, set legibility to "partial" or "illegible", write [?] in raw_text, and list it in unreadable_parts.
- One entry in `panels` per physical sign panel, top to bottom (panel_index 0 = top).
- raw_text is verbatim, including line breaks as spaces.
- Days: expand ranges into explicit codes (e.g. "MON-FRI" -> ["Mon","Tue","Wed","Thu","Fri"]).
- Times: 24-hour HH:MM local. "8AM-6PM" -> start "08:00", end "18:00". Overnight windows keep end < start
  ("10PM-6AM" -> "22:00","06:00"). "MIDNIGHT" as an end time is "24:00".
- Set applies_at_all_times only if the panel says ANYTIME / AT ALL TIMES or has no hours by design.
- "2 HOUR PARKING" -> kind maximum_stay, max_stay_minutes 120. A meter/pay panel with a limit -> kind
  payment_required with max_stay_minutes set.
- "EXCEPT VEHICLES WITH AREA R PERMITS" -> exempt_permits ["Area R"].
- "HOLIDAYS EXCEPTED" -> except_holidays true.
- arrow: direction the arrow points as seen by someone facing the sign.
- sign_stack_complete: "yes" only if the whole pole is visible with no panel cut off at the top or bottom.
- Do not decide whether parking is free or allowed. Only transcribe and structure.
"""


def output_json_schema() -> dict:
    return SignObservation.model_json_schema()


def full_prompt() -> str:
    """Instructions plus schema, for providers without native structured-output support."""
    return INSTRUCTIONS + "\nJSON schema:\n" + json.dumps(output_json_schema(), indent=2)
