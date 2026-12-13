# L1-E evidence — legal fit from rules

Task / spec sections / ACs: L1-E in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10, with L1-B (merged in #173), §12 boundaries and §13 stop conditions. This step is tests and proposal only; no implementation code.

Baseline SHA → head SHA: `f0ff303565b2cad69bae246f79b41bbf92222ad6` (`origin/main`) → `67b7a40` (`test(scoring): RED contract for legal fit from rules`). The evidence file is committed after the test commit.

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode/deepseek-v4.1-flash`; effort not exposed; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-E is not HA). No protected test or protected document was edited.

Files changed:

- `backend/tests/test_agents/test_l1e_legal_fit.py` — the RED contract: one test per spec table row plus the cross-path and neutral tests.
- `docs/implementation-reports/decision-layer/L1-E-evidence.md` — this report and proposal.

RED: test names and failure output (short):

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1e_legal_fit.py`

Result: `10 failed` in 0.51s. Collection reports `10 tests collected`; every failure is the missing proposed public function, not a fixture or syntax error:

```text
E   ImportError: cannot import name 'legal_fit' from
    'app.agents.tools.local_scorer'
    (.../backend/app/agents/tools/local_scorer.py)
```

The ten failing tests are:

- `test_uk_ir35_conflict_penalises_location`
- `test_uk_sponsorship_unavailable_zeroes_location`
- `test_us_sponsorship_unavailable_zeroes_location`
- `test_us_clearance_gap_penalises_location`
- `test_de_work_permit_required_zeroes_location`
- `test_de_language_b2_penalises_location`
- `test_in_immediate_joiner_penalises_location`
- `test_in_work_pattern_mismatch_penalises_location`
- `test_legal_fit_identical_across_paths`
- `test_legal_fit_neutral_without_preferences`

Fixture sanity check: the test profiles and jobs were constructed with synthetic data only; the base L1-B `location_match` is `1.0` for the eight row cases and `0.3` for the low-base cap check. No fixture error was observed.

GREEN: none yet. The implementation is intentionally absent until the owner confirms this proposal.

Regressions run: not run; there is no implementation. `pytest --collect-only` succeeded for the new file.

Model calls in tests: fake / none. No live model or network call; the LLM-path assertion uses the same `AsyncMock` triage/primary pattern as the L1-B tests.

Privacy / deletion / fencing evidence: synthetic jobs only (`example.invalid` URLs, synthetic descriptions). No `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read. No port 3000/8000/8080/8081/8082/8090 was used.

Migration: none. L1-E changes no schema, dependency, weight or threshold.

Not run / known limits:

- No implementation, so the tests fail at the missing `legal_fit` import. That is the intended RED state.
- The proposal values below are not yet approved; the tests encode them as the proposed contract.
- `ScoringWeights` defaults and `shortlist_threshold` are unchanged.

Ready for review: RED ready — the failing contract is committed and the proposal below is ready for owner confirmation. Do not implement until the owner confirms.

## PROPOSAL (owner confirmation required)

### Contract

`legal_fit(job, profile) -> float | None` returns a **cap** on `location_match` for the strongest triggered legal row, or `None` when no row applies. `rule_rate_location` applies:

```text
location = min(l1b_location, legal_fit(job, profile))  if legal_fit is not None
location = l1b_location                                otherwise
```

This is a cap, not a multiplier: a legal row never raises a lower L1-B location. Multiple rows combine by **lowest cap wins**; a `0` row dominates every other row. The local, semantic and LLM paths all call `rule_rate_location`, so they return the same value.

### Effect per row

| Locale | Preference | Job signal | Proposed effect | One-line reasoning |
|---|---|---|---|---|
| uk | `ir35_preference=outside` / `inside` | stored `ir35_status` is the opposite value | cap `0.5` | Tax-status conflict is a real mismatch but the location is still workable. |
| uk | `right_to_work=requires_sponsorship` | text says no sponsorship | `0.0` | Without sponsorship the candidate cannot legally take the role. |
| us | `work_auth=requires_sponsorship` | text says no sponsorship | `0.0` | Same legal gate as the UK sponsorship row. |
| us | `clearance` | job requires a clearance level above the candidate's | cap `0.25` | Clearance is a strong gate; keep a small amount for location fit when the role is otherwise reachable. |
| de | `work_permit=requires_sponsorship` | text requires EU citizenship or a German permit | `0.0` | Candidate has no EU/German work authorization. |
| de | `language=none` / `basic` | text requires German B2 or above | cap `0.5` | Language is a strong fit signal, not a legal bar. |
| in | `notice_period=60_days` / `90_days` | text requires an immediate joiner | cap `0.5` | Availability mismatch, not a legal bar. |
| in | `work_preference=remote` / `hybrid` / `onsite` | stored `working_pattern` differs | cap `0.5` | Arrangement mismatch, not a legal bar. |

Neutral by rule:

- uk `ir35_preference=any`; an absent/`unknown`/`not_applicable` `ir35_status`; or a low base already below the cap.
- de `language=professional` or `native` even when the advert asks for B2+; `conversational` is also above the penalised threshold and is proposed neutral.
- in `notice_period=immediate`, `15_days` or `30_days` even when the advert says immediate joiner (the owner's below-60-days rule).
- Any empty preference or absent job signal.
- Locales `ae` and `ie`: no legal scoring guidance, so `legal_fit` returns `None` even when `legal_preferences` is populated.

### Job signals and exact patterns

All regexes are applied case-insensitively to the job description plus location text; stored fields take precedence where listed. Each pattern list is proposed as a module-level constant, not inline prose.

**uk `ir35_status` (stored field, no regex)**

- Trigger when preference is `outside` and status is `inside`, or preference is `inside` and status is `outside`.
- Example match: preference `outside`, job `ir35_status="inside"`.
- Example non-match: preference `outside`, job `ir35_status="outside"`, `"unknown"`, `None`, or `"not_applicable"`.

**uk `right_to_work=requires_sponsorship` (text)**

```text
r"\bno\s+(?:visa\s+)?sponsorship\b"
r"\bsponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided)\b"
r"\b(?:unable|cannot|can't|will\s+not|won't)\s+to\s+sponsor\b"
r"\bno\s+visa\s+sponsorship\b"
r"\bmust\s+(?:have|hold)\s+(?:the\s+)?right\s+to\s+work\s+in\s+the\s+uk\b"
r"\brequires?\s+(?:existing\s+)?(?:uk|british)\s+(?:right\s+to\s+work|work\s+authorisation)\b"
```

- Example match: `"No sponsorship available for this role."`
- Example non-match: `"Visa sponsorship available."`

**us `work_auth=requires_sponsorship` (text)**

```text
r"\bno\s+(?:visa\s+)?sponsorship\b"
r"\bsponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided)\b"
r"\b(?:unable|cannot|can't|will\s+not|won't)\s+to\s+sponsor\b"
r"\bno\s+visa\s+sponsorship\b"
r"\bmust\s+be\s+(?:a\s+)?us\s+citizen\b"
r"\bmust\s+be\s+(?:authorized|eligible)\s+to\s+work\s+in\s+the\s+us\s+without\s+sponsorship\b"
```

- Example match: `"Must be authorized to work in the US without sponsorship."`
- Example non-match: `"H-1B sponsorship available."`

**us `clearance` (stored preference + text rank)**

```text
rank: none=0, public_trust=1, secret=2, top_secret=3
public_trust: r"\bpublic\s+trust\b"
secret:       r"\b(?:active\s+)?secret\s+(?:security\s+)?clearance\b"
top_secret:   r"\btop\s+secret\b" | r"\bts\s*/\s*sci\b"
generic:      r"\bsecurity\s+clearance\s+(?:is\s+)?required\b"  -> rank 1
```

- Trigger when the advert's required rank is greater than the candidate's rank; cap `0.25`.
- Example match: candidate `none`, advert `"Active Secret clearance required."`
- Example non-match: candidate `secret`, advert `"Secret clearance required."`; or advert `"No clearance required."`

**de `work_permit=requires_sponsorship` (text)**

```text
r"\b(?:eu|european\s+union)\s+citizenship\b"
r"\b(?:must|required\s+to)\s+(?:be\s+)?(?:an?\s+)?(?:eu|eea)\s+citizen\b"
r"\bgerman\s+(?:work\s+permit|residence\s+permit|work\s+authorisation)\b"
r"\b(?:valid|existing)\s+(?:eu|german)\s+work\s+(?:permit|authorisation)\b"
```

- Example match: `"EU citizenship or a German work permit required."`
- Example non-match: `"Visa sponsorship available."`
- Other `work_permit` values (`eu_citizen`, `blue_card`, `work_permit`) do not trigger this row.

**de `language=none` / `basic` (text)**

```text
r"\bgerman\s+(?:at\s+)?(?:b2|c1|c2)\b"
r"\b(?:b2|c1|c2)\s+german\b"
r"\bfluent\s+german\b"
r"\bgerman\s+(?:language\s+)?(?:required|mandatory)\b"
r"\bdeutschkenntnisse\s+(?:b2|c1|c2)\b"
```

- Example match: `"German B2 required."`
- Example non-match: `"German is a plus."`
- No penalty for `professional`, `native`, or `conversational`.

**in `notice_period` (text)**

```text
r"\bimmediate\s+(?:joiner|start|availability)\b"
r"\bavailable\s+immediately\b"
r"\bjoin\s+immediately\b"
r"\bnotice\s+period\s*:?\s*immediate\b"
r"\bimmediate\s+requirement\b"
```

- Trigger only for preference `60_days` or `90_days`; cap `0.5`.
- Example match: preference `90_days`, advert `"Immediate joiner required."`
- Example non-match: preference `30_days`, same advert; or advert `"Notice period up to 30 days is fine."`

**in `work_preference` (stored `working_pattern`, no regex)**

- Trigger when preference is `remote`, `hybrid` or `onsite` and the stored `working_pattern` is a different known value.
- Example match: preference `remote`, job `working_pattern="onsite"`.
- Example non-match: preference `remote`, job `working_pattern="remote"`, `None`, or `"unknown"`.

### Locale data and `get_scoring_context`

Proposal: replace the prose `scoring_context` in `locales/uk.yaml`, `locales/us.yaml`, `locales/de.yaml` and `locales/in.yaml` with a structured `legal_rules` mapping (pattern lists, rank maps and cap constants). Remove or explicitly mark `scoring_context` unused in `ae.yaml` and `ie.yaml`; those locales have no legal rules. Keep `services/locale_service.get_scoring_context` as an unused compatibility function for this change, mark it deprecated, and remove it in a later cleanup. No production caller remains after L1-B.

### Shortlist cases to add to the synthetic set (one per row)

- `uk-ir35-conflict-01` — uk `ir35_preference=outside`, stored `ir35_status=inside`.
- `uk-sponsorship-unavailable-01` — uk `right_to_work=requires_sponsorship`, advert says no sponsorship.
- `us-sponsorship-unavailable-01` — us `work_auth=requires_sponsorship`, advert says no sponsorship.
- `us-clearance-secret-gap-01` — us `clearance=none`, advert requires secret clearance.
- `de-work-permit-required-01` — de `work_permit=requires_sponsorship`, advert requires EU citizenship/German permit.
- `de-language-b2-01` — de `language=basic`, advert requires German B2.
- `in-immediate-joiner-01` — in `notice_period=90_days`, advert requires immediate joiner.
- `in-work-pattern-mismatch-01` — in `work_preference=remote`, stored `working_pattern=onsite`.

The before/after shortlist counts for each case will be recorded on the implementation branch after the owner confirms the caps and patterns. No count is claimed yet.
