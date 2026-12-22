# Architecture

## Self-organizing collective
The eight original cells are starting capabilities, not a fixed taxonomy or ceiling. The ecosystem can create specialist cell profiles for any sector, industry, technology, supply-chain layer, geography, or emerging theme discovered in shared studies. Water and AI are initial discovery priorities, never exclusive universes.

Cells exchange source-backed studies. When at least two independent sources support the same emerging topic with confidence >= 0.65, the ecosystem creates a specialist profile with a research mission and parent-cell lineage. New specialists can share findings that lead to further specializations. There is no fixed sector count or predefined sector whitelist.

"Free reproduction" means free discovery and specialization, not uncontrolled execution of generated code. A new cell is a bounded research profile; it cannot create executable code, access secrets, place trades, or move money. Duplicate specialties are merged into the existing cell. Evidence provenance, timestamps, confidence, and lineage are retained.

## Data flow
1. Providers ingest timestamped observations and retain source/freshness metadata.
2. Existing cells independently interpret market, flow, institutional disclosures, fundamentals, macro context, patterns, risk, and learning outcomes.
3. Cells share studies with the collective ecosystem.
4. The ecosystem detects emerging topics and creates specialist profiles when independent evidence supports them.
5. Specialists investigate the full value chain: suppliers, customers, infrastructure, inputs, competitors, regulation, capital expenditure, and downstream beneficiaries.
6. The collective engine combines eligible directional evidence. Risk can block an actionable label.
7. Opportunity output includes reasons and underlying observations.

## Collective memory
- Local development defaults to SQLite.
- Production requires PostgreSQL via `DATABASE_URL`; production startup fails closed if only local SQLite is configured.
- Shared studies and microcell profiles persist in PostgreSQL across web-service restarts and deploys.
- The Render Free web service has ephemeral local storage, so it must not be used for the production database.
- A free external PostgreSQL provider such as Neon Free can be used, subject to its quotas. Free database compute may scale to zero and become temporarily unavailable if monthly compute or transfer quotas are exhausted. Use a provider backup/export routine before relying on the system for critical records.

## Microcell contract
Every analytical cell emits an Observation with asset, direction, bounded score, confidence, explanation, source, observed_at, freshness, and evidence. Missing data produces zero confidence, never fabricated values. Specialist profiles also carry a mission, parent-cell lineage, and supporting sources.

## Learning and validation
Shared studies may generate research specializations, but do not automatically validate investment hypotheses. Store immutable prediction snapshots and later outcomes. Evaluate by chronological walk-forward splits, fees/slippage assumptions, benchmark comparison, calibration, drawdown, and drift. Promote predictive models only after out-of-sample improvement and human review. Preserve rollback capability.

## Security boundaries
No broker credentials, trading endpoints, order functions, or money-transfer features. Keep API keys in environment secrets. Add authentication, rate limits, audit logging, database migrations, and resource quotas before public deployment.
