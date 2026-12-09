# U.S. Parking Assistant — Context for Cursor

Prepared: 2026-11-11  
Purpose: Self-contained product and domain brief for planning and developing the app.  
Status: Research and design context. No application, integrations, field dataset, or accuracy benchmark has been implemented or validated yet.

## 1. Confirmed goal and scope

Build a phone app for visitors and people new to an area in the United States. A user photographs a parking sign, parking space, meter, or relevant surroundings, and the app helps determine whether payment is required.

Combine photo contents, location, public information, parking-provider data, and other relevant evidence to improve accuracy.

Confirmed requirements and boundaries:

- Geographic ambition: any place in the U.S. where parking rules may apply. Do not redefine the product as permanently limited to one city.
- Primary users: visitors and people unfamiliar with local rules.
- Primary question: “Do I need to pay for parking here?”
- Evaluate the intended stay, not only the instant the photograph is taken.
- Keep permission to park separate from the payment requirement. Paying does not establish permission to occupy a space.
- Rank sources for the particular location and fact being evaluated.
- The owner proposed weighted source aggregation. The recommended refinement is to weight evidence about facts, then evaluate applicable rules, rather than average final pay/do-not-pay answers.
- A collection of real, reviewed evaluation cases is an accepted direction.
- Technology stack is intentionally undecided.
- Monetization, competition analysis, market validation, and operating-cost optimization are not the current task. Focus on building the app.

Public streets, municipal facilities, and private parking locations are within the broad ambition. Their rules and authoritative sources differ. Track supported parking contexts explicitly instead of treating all locations as ordinary city street parking.

## 2. Proposed product behavior

Return these dimensions separately:

| Dimension | Proposed values or contents |
|---|---|
| Permission to park | Permitted, prohibited, conditional, unknown |
| Payment requirement | Required, not required, unknown, or not applicable when appropriate |
| Time applicability | Exact interval for which each conclusion applies |
| Price | Verified tariff or calculated amount if supported; otherwise unavailable |
| Maximum stay | Known duration limit and relevant conditions |
| Departure deadline | Earliest applicable time the vehicle must leave |
| Next change | When a fee, restriction, or other known rule changes |
| Explanation | Plain-language explanation tied to relevant evidence |
| Missing information | Specific unresolved conditions |
| Next action | Pay, move, confirm location, provide another photo, or check a named condition |

A known payment requirement can be reported even when the exact price is unavailable. A known fee schedule does not establish permission to park.

Hypothetical example:

“Payment is required until 6 p.m. Parking becomes prohibited at 7 p.m. Your requested departure is 8 p.m., so you must move the vehicle by 7 p.m.”

This example is illustrative, not a rule for an actual location.

The answer should be usable quickly by someone unfamiliar with local terminology. Show the result first; supporting evidence and detail can be expandable.

## 3. Information to collect per request

| Input | Details |
|---|---|
| Photos | Full sign stack, arrows, supplementary notices, curb markings, and enough surroundings to associate signs with the vehicle |
| Additional images when needed | Meter display, space number, payment-zone identifier, private-lot entrance terms, nearby signs |
| Location | Coordinates, reported accuracy, capture time, candidate curb/space/facility, side of street, jurisdiction/operator |
| Explicit location confirmation | User selects the actual curb or space when automatic matching is ambiguous |
| Stay | Arrival time and intended departure, interpreted in the location's time zone |
| Vehicle context | Vehicle category and only those attributes relevant to the rules |
| Eligibility | Relevant permit, accessibility parking entitlement, customer/guest status, or other applicable exception |
| Evidence metadata | Observation time, source publication/update information, effective dates, retrieval time, provenance |

Proposed default: an ordinary passenger vehicle without a local parking permit. Make this assumption visible and editable; do not silently ignore exceptions.

Distinguish the phone's position from the vehicle's position. A user may walk to a sign after parking. GPS alone should not force a match to the nearest curb.

A photo of a space with no visible sign or meter is not evidence that parking is free.

Ask only questions that can materially change the answer. Examples:

- “Include the bottom sign in the photo.”
- “Are you parked to the left or right of this pole?”
- “Photograph the payment-zone number.”
- “How long will you leave the car here?”
- “Do you hold the permit named on this sign?”

## 4. Nationwide coverage approach

Accept requests throughout the U.S. and report the evidence actually available for each request.

Proposed answer modes:

1. Location-backed: photographs and location are matched to relevant records and applicable local rules.
2. Sign-based: visible rules can be interpreted, but specified external checks remain unresolved.
3. Insufficient evidence: the app requests a targeted observation or explains what cannot be determined.

These describe evidence coverage, not legal guarantees or accuracy percentages.

Identify the responsible authority or operator before choosing sources. Municipal street parking, county/state-managed areas, airports, campuses, parks, garages, and private lots may require different source selection.

Use selected cities with accessible data as development and evaluation fixtures while preserving nationwide request handling. Seattle, San Francisco, and NYC are useful research examples; no launch city has been chosen.

Do not infer “free” or “permitted” from:
- A missing dataset row.
- An empty provider response.
- A failed request or unavailable service.
- A missing parking tag.
- Absence of a sign in the photo.
- An existing parked vehicle.
- Acceptance of a payment.

Keep “no applicable restriction found” distinct from “sufficient evidence supports this conclusion.”

## 5. Source inventory

These sources were identified through documentation research during this discussion. Availability, field completeness, live access, geographic coverage, update behavior, and reuse rights must be verified before integration. No commercial credentials or contracts have been obtained.

| Source | Potential contribution | Integration considerations |
|---|---|---|
| Seattle DOT maps and data [S1] | Pay stations, rates, hours, maximum stays, signs, blockfaces, peak-hour restrictions, temporary reservation information | Multiple complementary layers; verify identifiers, geometry, current records, and local completeness |
| San Francisco Meter Policies [S2] and meter guidance [S3] | Meter IDs, effective dates, daily schedules, hourly rates, time limits; links to location data | Published update process is daily; actual curb verification and exceptional conditions require separate assessment |
| NYC parking signs [S4] and meter information [S5] | Current and historical sign records; separate meter-rate zones and payment rules | Filter historical records; join signs, exact location, rates, and current exceptions |
| Official notices, calendars, and permit systems [S6–S9] | Holiday exceptions, emergency suspensions, construction/event restrictions, temporary notices | May be APIs, files, web pages, or systems requiring direct access arrangements |
| Parkopedia [S10] | On-street/off-street locations, prices, operating hours and other attributes via API/feed | Obtain target-area samples; verify restrictions, freshness, rights, and access |
| HERE On-Street Parking [S11] | Prices, road-segment parking classifications, limits, permit and vehicle restrictions | Confirm supported geography and field completeness |
| INRIX Parking Services [S12] | On-street curb and off-street parking data | Use current product documentation; older INRIX endpoints may be legacy |
| OpenStreetMap [S13] | Street-side geometry, fee, maximum-stay, access, and conditional-restriction tags where mapped | Supplementary coverage; absent tags are unknown; review ODbL obligations |
| Payment providers/operators [S14] | Potential zone IDs, tariffs, hours, payment destinations and integrations | Public consumer functionality does not establish open API access or data reuse rights |
| Own surveys/user submissions | Recent photos, changed signs, location corrections, discrepancy reports | Preserve timestamps and provenance; review before changing shared conclusions |
| Street-level imagery | Possible supplementary historical/visual context where licensed | Check age and reuse rights; do not assume imagery may be scraped into a proprietary sign database [S19] |

Availability/occupancy prediction is separate from fee determination. Payment transactions or occupancy data do not by themselves establish whether a visitor may park for free.

Supporting domain references:
- Open Mobility Foundation Curb Data Specification: vocabulary and exchange format for curb locations, uses, policies, schedules, restrictions, and pricing. It is not a nationwide data feed. [S15]
- FHWA parking-sign guidance: sign types and arrow conventions. Local rules still determine applicability and meaning. [S16]
- Local parking guidance and codes: required for interpretation, exemptions, and precedence. [S7–S9, S17]

## 6. Source registry

Maintain a registry describing each source:

- Source ID, name, type, responsible authority/operator, and documentation URL.
- Geographic coverage and supported parking contexts.
- Fields supplied and known omissions.
- Access mechanism and availability status.
- Stable identifiers for zones, spaces, meters, signs, facilities, and curb segments where available.
- Spatial resolution and matching limitations.
- Published update cadence and any actual observation/verification timestamps.
- Effective-date and historical-record semantics.
- Upstream provenance and dependency on other sources.
- Applicable usage rights and attribution requirements.
- Health/failure state and fallback behavior.
- Measured reliability by jurisdiction and field as evaluation evidence becomes available.

Source reliability is not one global scalar. A provider may be useful for meter prices in one area and incomplete for temporary restrictions in the same area.

## 7. Evidence ranking and weighting

Separate three questions:

1. What does this evidence say?
2. Does it apply to this vehicle, place, and time?
3. How do the applicable rules interact?

First filter or flag applicability:
- Correct space, curb, lot, or payment zone.
- Correct effective dates and time interval.
- Correct vehicle and eligibility conditions.
- Active record rather than historical, removed, cancelled, or expired information.
- Authenticity/authorization where relevant.
- Adequate spatial association.

An unrelated record should not enter the calculation. Uncertain applicability remains an explicit uncertainty.

Then assess evidence quality:
- Authority for this particular fact.
- Spatial precision.
- Observation/verification freshness.
- Text, arrow, date, and exception extraction reliability.
- Completeness of the relevant context.
- Independence from other evidence.
- Empirically demonstrated reliability.

Use weighted scores, if helpful, to rank or support individual factual claims. Initial weights are heuristics to validate, not calibrated probabilities. No numerical weights or acceptance thresholds have been agreed.

Do not:
- Average final legal/payment decisions.
- Let many weak sources outvote a decisive applicable restriction.
- Treat three copies of one city record as three independent confirmations.
- Treat a recent download as recent verification at the curb.
- Let high OCR confidence hide missing signs or uncertain location.
- Resolve a contradiction silently.

A sign photo can accurately establish a regular schedule while an official holiday notice changes its application for today. Both facts should be retained.

Hypothetical combination:
- Municipal record: paid parking Monday–Saturday.
- Provider: regular tariff of $2/hour.
- Current authorized notice: no parking during the requested period.

These are not necessarily conflicting factual claims. Apply the prohibition for its interval; do not vote between “paid parking” and “no parking.”

## 8. Proposed domain records

Keep raw observations separate from interpreted rules and final decisions.

| Record | Suggested contents |
|---|---|
| Request | Photos, capture context, location candidates, local arrival/departure, vehicle profile, explicit assumptions |
| Place | Curb segment/space/facility/zone identity, geometry, side of street, managing authority/operator, match uncertainty |
| Evidence | Source ID, original observation/text/reference, upstream provenance, timestamps, extraction details, geographic association, confidence components |
| Rule | Type, geographic extent, recurring schedule, effective period, vehicle/permit conditions, exceptions, price, duration limits, links to evidence |
| Decision | Findings by time interval, payment/permission statuses, supported price, deadlines, reasons, evidence references, unresolved issues, requested follow-up |
| Coverage assessment | Sources checked, relevant sources unavailable, known omissions, unresolved signs/locations, basis for returning an answer |

Suggested rule types include payment-required, parking-prohibited, permit-required, maximum-stay, loading-only, vehicle-restricted, and explicit exceptions/suspensions. This is a proposed starting vocabulary, not a finalized schema.

Preserve the difference between:
- Observed time.
- Retrieved time.
- Source update time.
- Effective-from/effective-to.
- Last verified time, when genuinely available.

Do not invent timestamps or certainty when a source does not provide them.

## 9. Decision process

1. Gather the initial photo, location, intended stay, and visible assumptions.
2. Identify candidate spaces/curbs and responsible authorities/operators.
3. Extract sign text, arrows, dates, hours, prices, identifiers, and conditions. Preserve unreadable or ambiguous parts.
4. Retrieve relevant sources from the registry.
5. Normalize evidence while preserving provenance and upstream dependencies.
6. Associate evidence with the exact place; request confirmation if a different association could change the outcome.
7. Determine which individual rules apply.
8. Divide the requested stay at relevant changes in fees, restrictions, dates, or other conditions.
9. Apply jurisdiction-specific exceptions and rule relationships; enforce maximum stays and applicable restrictions.
10. Produce separate permission/payment findings with the evidence and remaining uncertainty.
11. Ask a targeted follow-up when the missing information is observable and would materially improve the result.

AI may assist with extraction and explanations, but unsupported generated claims must not become authoritative rules. Rule evaluation must be traceable and reproducible from the evidence, request, and applicable rule versions.

Do not assume the newest item always wins or that every temporary sign overrides every other rule. The documented treatment differs by jurisdiction. NYC's code addresses authorized temporary signs superseding posted rules for their specified dates/times; SFMTA states its temporary no-parking signs do not supersede existing restrictions. Implement local semantics, including authenticity and applicability. [S9, S17]

Known future events can change an answer. Future unannounced changes cannot be guaranteed away. Keep an “evaluated as of” timestamp and state the requested interval.

## 10. Important scenarios

Include at least:

- Multiple signs with overlapping schedules or different arrows.
- Wrong side of street, incorrect meter, adjacent payment zone, or user standing away from the vehicle.
- Signs farther along the block or missing from the photo.
- Night photographs, glare, blur, obstruction, small text, unreadable dates.
- Free-to-paid and paid-to-free transitions during a stay.
- Parking becoming prohibited before departure.
- Overnight stays, midnight, seasonal dates, time-zone and daylight-saving boundaries.
- Holidays that suspend only selected rules.
- Temporary event, construction, moving, or emergency restrictions.
- Resident permits that waive a time limit without waiving payment.
- Relevant accessibility/vehicle-category exceptions.
- Maximum-stay and re-parking rules where applicable.
- Broken/covered meters and local rules governing them.
- Private-lot entrance conditions, customer validation, permit-only spaces.
- General restrictions involving curbs, driveways, hydrants, or crossings, with local applicability and observed context checked.
- Contradictory records, stale data, missing rows, provider outages, and unsupported areas.

Concrete researched examples:
- NYC warns that a relevant sign may be elsewhere on the block and its online map may omit new/temporary changes. [S7]
- On November 11, 2026, NYC's Veterans Day guidance suspended alternate-side street cleaning while meters remained in effect. Treat this as a dated example, not a permanent hardcoded rule. [S8]
- SFMTA explains that residential permits can waive certain time limits without generally waiving meter payment; specific signed exceptions exist. [S3]

## 11. Evaluation plan

Proposed initial discovery dataset: approximately 300–500 real parking situations, subject to collection feasibility. This quantity is not a production acceptance threshold or proof of nationwide accuracy.

For each case, retain:
- Exact vehicle location and enough surrounding evidence.
- Photos and capture time.
- Vehicle/permit assumptions.
- Arrival/departure interval.
- Relevant source snapshots or references where reuse is allowed.
- Independently reviewed permission and payment labels, reasons, and unresolved ambiguity.

Evaluate multiple times/durations for some locations, but keep related cases from the same location in the same development/evaluation partition. Include geographic holdouts to assess generalization.

Compare photo-only, location-data-only, and combined approaches.

Track:
- Incorrect “no payment required” answers: counts and rate among such answers.
- Incorrect “parking permitted” answers: counts and rate among such answers.
- Unnecessary payment/prohibition warnings.
- Wrong-space or wrong-zone matches.
- Price/deadline correctness where supported.
- Answer coverage versus abstention.
- Follow-up frequency and whether it resolves uncertainty.
- End-to-end response time.
- Performance by location type, jurisdiction, sign complexity, and source availability.

Do not report a single overall accuracy number without these breakdowns. Calibrate any user-facing probability against held-out outcomes. Never relabel ambiguous ground truth as confidently free/permitted.

## 12. Data handling and implementation constraints

- Verify source access and reuse rights before depending on it; documentation availability is not integration readiness.
- Google Street View content has extraction, storage, and derived-content restrictions. Do not assume bulk sign harvesting is permitted. [S19]
- OpenStreetMap use entails attribution and ODbL considerations. [S18]
- Define retention and reuse consent for user photos and location history.
- Minimize unnecessary personal data. A basic rule check does not require collecting a license plate.
- Consider redaction of bystander faces/plates when storing or sharing evidence.
- Show only verified payment destinations; a photographed identifier or QR code needs validation.
- Preserve enough permitted evidence to explain or reproduce a decision.
- Keep source provenance, errors, and coverage limitations observable.

Payment execution, occupancy prediction, reservations, ticket appeals, and automated reminders are potential later features, not confirmed requirements of this brief. Payment instructions or a verified provider handoff may support the core answer without building a payment platform.

## 13. Open implementation decisions

Do not present these as settled:

- Technology stack and application architecture.
- Initial integrations and credentials.
- Exact data schemas and geographic matching method.
- Extraction approach and model/provider choices.
- Numerical evidence weights, calibration, and decision thresholds.
- Source refresh, caching, and historical-version policy.
- Priority for validating private facilities and unusual jurisdictions.
- Photo retention and user-contribution review policy.
- Offline behavior and unavailable-source handling.
- Whether to include verified payment links and notifications in the first release.

Current priorities for Cursor: translate this context into a domain model, source-registry design, explainable decision process, capture/follow-up flow, and evaluation plan. Preserve nationwide scope. Separate confirmed requirements from proposed defaults and open choices. Use repository constraints if a repository is supplied. Do not begin by revisiting monetization or market validation.

## 14. Research references

Sources below were consulted during the discussion. Re-check relevant documentation and local rules before implementation. The links document candidate inputs and domain examples, not tested coverage or guaranteed accuracy.

- [S1: Seattle DOT — Maps and Data](https://www.seattle.gov/transportation/projects-and-programs/programs/parking-program/maps-and-data)
- [S2: San Francisco — Meter Policies](https://data.sf.gov/Transportation/Meter-Policies/qq7v-hds4)
- [S3: SFMTA — Parking Meters](https://www.sfmta.com/getting-around/drive-park/parking-meters)
- [S4: NYC — Parking Regulation Locations and Signs](https://data.cityofnewyork.us/Transportation/Parking-Regulation-Locations-and-Signs/nfid-uabd)
- [S5: NYC DOT — Parking Meters and Rates](https://www.nyc.gov/html/dot/html/motorist/parking-rates.shtml)
- [S6: NYC311 — Alternate Side Parking and Street Cleaning](https://portal.311.nyc.gov/article/?kanumber=KA-01011)
- [S7: NYC311 — Parking Signs and Rules](https://portal.311.nyc.gov/article/?kanumber=KA-01026)
- [S8: NYC311 — Veterans Day](https://portal.311.nyc.gov/article/?kanumber=KA-03256)
- [S9: SFMTA — Temporary Signage](https://www.sfmta.com/permits/temporary-signage)
- [S10: Parkopedia — Parking Data](https://business.parkopedia.com/parking-data)
- [S11: HERE — On-Street Parking](https://docs.here.com/parking/docs/readme-summary)
- [S12: INRIX — Parking Services 3.0](https://parking-api.inrix.com/doc/v3/bulk/)
- [S13: OpenStreetMap — Street Parking](https://wiki.openstreetmap.org/wiki/Street_parking)
- [S14: ParkMobile — Integrations](https://www.parkmobile.io/parking-providers/integrations)
- [S15: Open Mobility Foundation — Curb Data Specification](https://github.com/openmobilityfoundation/curb-data-specification)
- [S16: FHWA — MUTCD Chapter 2B, parking-sign guidance](https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/Chapter2b.pdf)
- [S17: NYC Traffic Rules — Section 4-08](https://codelibrary.amlegal.com/codes/newyorkcity/latest/NYCrules/0-0-0-63770)
- [S18: OpenStreetMap — Copyright and License](https://www.openstreetmap.org/copyright)
- [S19: Google — Street View Static API Policies](https://developers.google.com/maps/documentation/streetview/policies)
- [S20: SFMTA — How to Park Legally](https://www.sfmta.com/getting-around/drive-park/how-avoid-parking-tickets)

Existing products identified during research were [Parky](https://www.parky.ai/) and [SpotAngels](https://www.spotangels.com/). They are background context only; competitor analysis is outside the current implementation task.
