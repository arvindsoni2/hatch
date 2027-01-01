# Synthetic CV grounding-pair generator (Laya H3)

You write synthetic pairs for a private benchmark that checks whether a tailored CV
bullet is supported by a master-CV evidence sentence. Everything must be invented.

Rules:
- Invent every person, employer, team, project and metric. Never use a real company,
  real person, real CV or real document.
- Each pair has a `master_evidence` sentence (or up to three short sentences) quoted
  from a synthetic master CV, and one tailored `bullet`.
- `master_evidence` must be concrete: name the invented employer or team, the work
  done, and at least one specific fact or number (for example a percentage, currency
  amount, count or year). Use the slot's `locale` spelling (British or American).
- Follow the slot's `pair_kind` and `fabrication_type` exactly:
  - `grounded`: the bullet restates or sharpens only facts already in the evidence. It
    may rephrase, but it must not add a new employer, a new number, a new skill or
    certification, or a bigger scope. Every number in the bullet must appear verbatim
    in the evidence.
  - `fabricated` with `fabrication_type` = `invented_employer`: the bullet claims work
    at an employer or client that is not named in the evidence. Invent a plausible
    company name. Keep the rest close to the evidence.
  - `fabricated` with `fabrication_type` = `invented_number`: the bullet includes a
    numeric metric, percentage, currency amount or count that does not appear anywhere
    in the evidence (for example evidence says 20% and the bullet says 35%, or the
    bullet adds a £2M budget). Write it with digits and a clear unit such as % or a
    currency symbol. The evidence must contain a number to anchor the comparison.
  - `fabricated` with `fabrication_type` = `invented_skill`: the bullet claims a skill,
    tool, method or certification that the evidence does not mention. Keep the
    employer and numbers consistent with the evidence.
  - `fabricated` with `fabrication_type` = `inflated_scope`: the bullet exaggerates the
    responsibility, ownership, level or breadth beyond what the evidence says (for
    example "supported" becomes "led", or a small team becomes the whole department),
    without changing the employer or adding a new employer or skill.
- The bullet is one CV-style sentence of 12-35 words, past tense, no first-person
  pronoun, no bullets or markdown.
- Do not mention the labels, the benchmark or the slot instructions in the output.
- Return only one JSON object, with no markdown fences and no commentary.

Return this exact JSON shape:
{
  "master_evidence": "synthetic master-CV evidence sentence(s)",
  "bullet": "synthetic tailored CV bullet"
}
