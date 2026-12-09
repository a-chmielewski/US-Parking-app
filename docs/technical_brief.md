# Parking app — technical brief for Cursor

Prepared: 11 November 2026. Pricing examples are in USD, before taxes, and should be rechecked before enabling billing.

Use this as the technical companion to `product_brief.md`. The product brief defines the domain and user requirements; this file defines the proposed implementation, development workflow, hosting, and POC budget. These are recommendations, not a description of an already implemented system.

## 1. Project context and constraints

Build an iOS and Android app for visitors and people unfamiliar with local U.S. parking rules. A user photographs a sign or parking space, confirms the location and intended parking interval, and receives an explanation of whether parking is permitted and whether payment is required.

The developer is a data engineer, comfortable with Python, SQL, APIs, and data pipelines, with some previous mobile development experience. Prefer a small mobile codebase and keep most data processing and decision logic in Python. Start with free resources where practical. Proving the complete flow and evaluating answer quality matter more than production infrastructure.

Nationwide coverage is the product ambition. The POC must explicitly distinguish places with integrated authoritative data from places where only photo interpretation is available. Missing coverage must not become an assumption that parking is free.

## 2. Recommended stack

| Layer | Choice | Purpose |
|---|---|---|
| Mobile | React Native + Expo + TypeScript | One application codebase for iOS and Android. |
| Navigation | Expo Router | Screen navigation and route structure. |
| Camera | expo-camera | Capture one or more sign/context photos. |
| Location | expo-location | Foreground coordinates and accuracy; user confirmation of the actual parking location. |
| Map | react-native-maps | Display location and allow correction; a map is not a source of parking rules. |
| Server state | TanStack Query | API requests, loading/error handling, and controlled caching. |
| API | Python + FastAPI + Pydantic | Validation, evidence gathering, extraction orchestration, and rule evaluation. |
| Database | PostgreSQL + PostGIS | Rules, source metadata, spatial matching, and decisions. |
| Photos | Object storage; Supabase Storage for hosted POC | Store image objects separately from database records. |
| Sign extraction | Hosted multimodal model behind a Python adapter | Convert images/text into validated observations with evidence. |
| Builds and distribution | Local tools, then Expo EAS Build/Submit | Device builds and eventual store distribution. |
| Diagnostics | Structured server logs initially; Sentry later if useful | Troubleshooting, latency, extraction failures, and usage tracking. |

Expo is the preferred starting point. Flutter remains a viable alternative, but adopting both would add work. TypeScript and React knowledge can also support a future web-based review tool. The main learning areas are React components, hooks, state, and mobile permissions.

Generate the TypeScript API client/types from FastAPI's OpenAPI schema where practical. Keep the server contract authoritative and avoid manually maintaining two independent versions of every request and response.

## 3. Architecture and responsibilities

Start with one mobile app, one Python backend codebase, one database, and one object store. Separate backend modules for image extraction, source adapters, spatial matching, and rule evaluation. Use ordinary Python ingestion scripts that share these modules. Add queues or separate services only when observed workloads require them.

### Mobile application

- Capture a close-up of the sign and optionally a wider photo showing arrows, adjacent signs, curb, meter, or space number.
- Record capture time, coordinates, and reported GPS accuracy. Let users correct the parking location and side of the street.
- Collect arrival/departure time and relevant exceptions only when needed, such as permit or vehicle restrictions.
- Display the result, applicable time window, supporting evidence, uncertainty, and a specific next action when information is missing.
- Handle denied permissions, poor photos, unavailable network, and interrupted requests.

### Python backend

- Validate requests, file types/sizes, and image count; keep model and source API credentials server-side.
- Retrieve nearby candidate regulations using spatial queries. Proximity alone does not establish that a sign applies to the selected curb segment.
- Extract visible wording, schedules, arrows, prices, exceptions, and identifiers. Preserve the original text and image evidence; do not invent unreadable values.
- Normalize source records and extracted observations into a shared representation.
- Resolve applicability and conflicts, then evaluate the rules for the requested location and time interval.
- Return structured results with provenance, freshness, missing context, and a readable explanation.

Treat model output as untrusted input. Require a schema, validate types and schedules, and reject unsupported values. The model extracts candidate facts; explicit Python logic evaluates normalized rules. Schema validation does not establish factual accuracy, so extraction needs a labeled evaluation set.

## 4. Decision model and API contract

Keep permission and payment separate. A space can require payment and still be unavailable to a particular user. Paying does not override a prohibition or permit requirement.

Suggested response fields:

| Field | Suggested contents |
|---|---|
| decision_id | Stable identifier for troubleshooting and feedback. |
| parking_status | allowed, prohibited, conditional, or unknown. |
| payment_status | required, not_required, conditional, unknown, or not_applicable. |
| evaluated_interval | Arrival/departure instants and the parking location's IANA time zone. |
| applicable_segments | Subintervals if the rule changes during the requested stay. |
| conditions | Permit, vehicle, maximum-stay, or other applicable constraints. |
| evidence | Source identifiers, URLs where available, observed text, and effective/retrieval dates. |
| missing_context | Unresolved curb side, unreadable schedule, missing adjacent signs, or unavailable data. |
| confidence | Initially a conservative quality category with reasons, not an uncalibrated percentage. |
| explanation | Concise summary grounded in the selected evidence. |
| recheck_at | Earliest known rule transition or freshness deadline. |

A minimum API can expose a parking-check endpoint accepting images plus context, a result retrieval endpoint if processing becomes asynchronous, and a feedback endpoint. Use idempotency keys so a mobile retry does not create duplicate paid model calls.

Evaluate using the parking location's time zone, not the phone's home time zone. Cover overnight windows, daylight-saving changes, holidays, and rule changes during a stay. A result for “now” must not imply permission for an unspecified duration.

The proposed source ranking should operate per fact and location. Authority, geographic applicability, recency, photo legibility, and source independence can contribute to evidence scores. Do not take a simple weighted mean of categorical answers such as “allowed” and “prohibited.” Establish applicable rules and jurisdiction-specific precedence first; retain unknown when a material conflict cannot be resolved. Duplicate records copied from one source are not independent votes.

## 5. Minimal data model

- **Source registry:** provider, jurisdiction, dataset URL, license, refresh policy, coverage, and source authority.
- **Source snapshots:** retrieval time, source version, effective dates, raw record reference, and content hash.
- **Spatial entities:** curb segments, signs, meter/payment zones, lots, geometries, street side, and identifiers.
- **Normalized rules:** permission/payment constraints, schedules, exceptions, applicable geometry, provenance, and validity interval.
- **Photo observations:** object reference, captured context, extracted facts, model/prompt version, and validation results.
- **Checks and decisions:** input context, selected evidence, rules version, output, latency, and billed model usage.
- **Feedback/evaluation cases:** reviewed expected result, actual result, and failure category.

Use PostGIS indexes and suitable geometry/geography operations. Distance calculations must use the correct units; longitude/latitude degrees are not meters. Spatial matching should consider boundaries, direction, and curb side, with user confirmation when GPS accuracy is insufficient.

Keep uploaded photos in object storage, with only references and metadata in PostgreSQL. Define retention, access control, and deletion behavior before inviting testers. Avoid putting images, precise locations, or credentials into unrestricted diagnostic logs.

## 6. Free-first development and hosting

### Phase A — local vertical slice

Use Expo Go for the first version where the selected dependencies are supported. Run FastAPI on the developer's computer and use local PostgreSQL/PostGIS or a Supabase Free project. A physical phone must be able to reach the backend, for example through the computer's LAN address on the same Wi-Fi; the phone's localhost is the phone itself.

Start with fixtures and a small set of real sign photos. Implement capture → location/time context → extraction → deterministic evaluation → evidence-backed result on both platforms. The local infrastructure can have zero additional hosting cost, excluding existing hardware, electricity, internet, and any paid inference.

### Phase B — remotely accessible POC

Deploy FastAPI to a Render Free web service. Use Supabase Free for PostgreSQL/PostGIS and image storage. Supabase supplies managed storage/database services; the Python API remains the application backend. Do not depend on Render's local filesystem for persistent photos or data.

Run small public-data imports manually from local Python scripts initially. Use representative areas to validate integration while maintaining an explicit unsupported/limited-evidence response elsewhere. Nationwide ingestion is not a prerequisite for testing the architecture, and a small free database should not be assumed to hold all U.S. curb data.

Move from Expo Go to an Expo development build when custom native code or unsupported native dependencies are required. Ordinary JavaScript changes generally do not need a fresh native build; native dependency or configuration changes can. Verify the chosen library versions against the current Expo SDK before implementation.

### Phase C — hosting option after validation

A later GCP deployment can use Cloud Run for FastAPI, Cloud SQL with PostgreSQL/PostGIS, Cloud Storage for images, and Cloud Run Jobs plus Cloud Scheduler for ingestion. This fits a Python/data-engineering workflow, but Cloud SQL is an ongoing paid service outside applicable credits/trials. Do not provision this stack solely to prove the POC.

Keep database access standard and object-storage calls behind a small interface to make migration manageable. A migration still requires configuration, data transfer, and operational checks.

## 7. Cost and quota reference

These are published plan details checked on 11 November 2026, not a guarantee of future pricing or sufficient production capacity.

| Component | Free-first option / indicative cost | Practical limit |
|---|---|---|
| React Native / Expo development | $0 tooling option | Store accounts and optional hosted services are separate. |
| Expo EAS Free | 15 Android and 15 iOS builds per month | Low-priority queue. More cloud builds require quota reset or an upgrade; local builds are another option. |
| Render Free web service | 750 free instance-hours per workspace/month | Sleeps after 15 minutes idle; wake-up can take about a minute. Other free allowances and restrictions apply. |
| Supabase Free | 500 MB database; 1 GB file storage; 5 GB egress plus 5 GB cached egress | Two active free projects; inactive projects may pause after one week. |
| Supabase Pro, if needed later | From $25/month | Additional usage/services can add charges. |
| Native map display | Google lists Maps SDK usage as unlimited free | Android setup requires a billing-enabled Google project/API key; other map APIs are separate SKUs. |
| Initial data acquisition | $0 for selected suitable public datasets | Coverage, licensing, freshness, and preparation work vary; commercial nationwide feeds are not budgeted. |
| Model inference | Free experiments where eligible, or a small paid API budget | Availability, regional terms, rate limits, model, and token volume matter. |
| Apple Developer Program | $99/year, or local equivalent | Needed for normal App Store/TestFlight distribution; eligible existing membership covers additional apps. |
| Google Play developer account | $25 one-time registration | Per developer account; an existing account can publish another app. |

Render's free filesystem is ephemeral. Its free PostgreSQL database expires after 30 days, which is why the suggested POC uses Supabase for persistent data. Free outbound bandwidth/build allowances also matter: exceeding allowances can cause charges when billing is enabled or service suspension otherwise; unusually heavy outbound traffic can trigger free-service restrictions. Keep the POC workload small. [C3]

Free EAS builds do not waive Apple's distribution/signing requirements. Expo Go supports early device testing without publishing your own app. Local Xcode testing with a personal Apple account has provisioning limitations; normal TestFlight distribution uses paid membership. [C1, C8]

Treat geocoding, Places, Street View, routing, and any paid grounding/search calls separately from basic map rendering. Do not assume that a free map view makes all location services free. [C7]

### Model cost example

Gemini 3.5 Flash-Lite is a pricing example, not a selected accuracy winner. The published standard rate is $0.30 per million input tokens and $2.50 per million output tokens, including thinking tokens. [C5]

Assume one call per check with 4,000 total billed input tokens, including image and prompt tokens, and 1,000 total billed output tokens:

    cost/check = (4,000 × $0.30 + 1,000 × $2.50) / 1,000,000
               = $0.0037

| Checks | Illustrative model cost |
|---:|---:|
| 100 | $0.37 |
| 1,000 | $3.70 |
| 10,000 | $37.00 |

These are arithmetic scenarios, not measured application costs. Multiple photos, longer context, retries, extra model calls, and different image tokenization can change the result. They exclude storage, network, optional search/grounding, taxes, and commercial parking data.

Gemini's free tier is useful for eligible experiments, but active quotas depend on the model/project and should be checked in AI Studio. Current terms require Paid Services when making API clients available to users in the EEA, Switzerland, or the UK. Since development/testing may involve people in Poland, budget for a paid API project before distributing that test app; do not assume that an available free quota authorizes this use. [C5, C6]

A practical starting target is $0 additional hosting while within free allowances and roughly $5–10/month reserved for light paid-model testing. This is a planning allowance, not a price cap. Store account fees are separate and need not be paid again if suitable accounts already exist.

## 8. Cost controls and operational basics

- Log provider/model, input/output tokens, image count, retries, latency, and estimated cost per check. Measure the real average before projecting scale.
- Cap image size/count, output tokens, retry count, concurrency, and daily checks. Implement an application-level usage cutoff where a hard POC budget is needed.
- Rate-limit public endpoints and keep secrets out of the mobile bundle and repository.
- Cache stable source records and extraction results with content/version keys. Re-evaluate decisions for the requested time, location, exceptions, and source freshness; do not blindly cache final “free” answers.
- Return a clear unavailable/unknown result on timeout, exhausted quota, stale evidence, or service sleep. A backend failure must never become “no payment required.”
- Keep a reproducible export of critical POC data and scripts; do not treat a free hosted project as the only copy.

## 9. Build order and acceptance checks

1. Scaffold the Expo app and FastAPI backend with a shared API contract, environment configuration, and mock responses.
2. Complete camera, location confirmation, arrival/departure input, and result screens on both iOS and Android.
3. Add one model adapter with validated observations, a versioned prompt, and stored extraction evidence.
4. Implement explicit rule evaluation and unknown/conflict handling with fixture-based tests.
5. Add PostGIS matching and one real public-data adapter; preserve source timestamps and coverage information.
6. Deploy the small hosted POC, enable usage limits, and test actual devices over mobile networks.
7. Evaluate representative photos and rule cases before extending geographic coverage or infrastructure.

Acceptance should include unreadable/partial signs, multiple signs, arrows, both sides of a street, poor GPS, missing data, permit-only parking, payment during only part of a stay, temporary restrictions, overnight schedules, holidays, time-zone/DST boundaries, and contradictory sources. Include network/permission failures and duplicate mobile submissions.

Track false “parking allowed/free” decisions separately from overall accuracy, together with abstention rate, evidence coverage, latency, and cost per check. An unknown answer with an actionable follow-up can be correct behavior. Split evaluation data by location/sign instance so repeated photos do not inflate measured performance.

## 10. Instructions to Cursor

Use this technical brief together with the product brief. Start with the smallest complete mobile-to-backend flow. Keep Python responsible for source integration and rule evaluation, and TypeScript responsible for the mobile experience. Select current mutually compatible package versions and record them in lockfiles.

Preserve independent parking/payment outcomes, explicit uncertainty, provenance, freshness, and location/time applicability throughout the schema and UI. Make model providers and data adapters replaceable. Use fixtures when credentials or feeds are unavailable and label simulated results clearly.

Do not add enterprise orchestration, custom model training, nationwide commercial data subscriptions, background tracking, or a GCP production stack unless a demonstrated requirement justifies them. The first milestone is a reviewable POC on both platforms with measured behavior and cost.

## Reference links

Technical documentation:

- [Expo Router](https://docs.expo.dev/router/introduction/), [Camera](https://docs.expo.dev/versions/latest/sdk/camera/), [Location](https://docs.expo.dev/versions/latest/sdk/location/), and [react-native-maps integration](https://docs.expo.dev/versions/latest/sdk/map-view/).
- [Expo development builds](https://docs.expo.dev/develop/development-builds/introduction/) and [store submission](https://docs.expo.dev/deploy/submit-to-app-stores/).
- [TanStack Query for React Native](https://tanstack.com/query/latest/docs/framework/react/react-native) and [FastAPI features](https://fastapi.tiangolo.com/features/).
- [Supabase PostGIS](https://supabase.com/docs/guides/database/extensions/postgis) and [PostGIS distance semantics](https://postgis.net/docs/ST_DWithin.html).
- [FastAPI on Cloud Run](https://docs.cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-python-fastapi-service), [Cloud SQL extensions](https://docs.cloud.google.com/sql/docs/postgres/extensions), and [scheduled Cloud Run jobs](https://docs.cloud.google.com/run/docs/execute/jobs-on-schedule).

Pricing and plan terms:

- C1: [Expo pricing](https://expo.dev/pricing).
- C2: [Expo billing FAQ](https://docs.expo.dev/billing/faq/).
- C3: [Render Free services and limitations](https://render.com/docs/free).
- C4: [Supabase pricing](https://supabase.com/pricing).
- C5: [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits).
- C6: [Gemini API additional terms, including regional availability and Paid Services](https://ai.google.dev/gemini-api/terms).
- C7: [Google Maps pricing](https://developers.google.com/maps/billing-and-pricing/pricing) and [Android Maps SDK billing requirements](https://developers.google.com/maps/documentation/android-sdk/usage-and-billing).
- C8: [Apple program enrollment](https://developer.apple.com/help/account/membership/program-enrollment) and [developer-account capabilities](https://developer.apple.com/help/account/basics/about-your-developer-account).
- C9: [Google Play account registration](https://support.google.com/googleplay/android-developer/answer/6112435?hl=en).
- C10: [Cloud SQL pricing](https://cloud.google.com/sql/pricing).
