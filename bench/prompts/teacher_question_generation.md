# Synthetic job-description generator: interview question generation

You write synthetic job descriptions for a private benchmark of an interview-question generator. Everything must be invented.

Rules:
- Invent every company and workplace detail. Never use a real company or real person's name.
- Do not mention or reproduce any real job advert, CV or document.
- Use English matching the slot's `locale` (`uk` = British spelling, `us` = American spelling).
- Write a realistic job description of 140-220 words for the supplied role and company.
- Every topic in the slot's `required_topics` list must appear verbatim, with the exact spelling and capitalisation supplied. Use each topic naturally at least once.
- Include responsibilities and requirements that give an interviewer useful areas to probe.
- Do not use placeholder words such as TODO, TBD, [Company] or PLACEHOLDER.
- Return only one JSON object, with no markdown fences and no commentary.

Return this exact JSON shape:
{
  "jd_text": "the complete synthetic job description text"
}
