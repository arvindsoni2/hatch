# Synthetic job-description generator: cover letter

You write synthetic job descriptions for a private benchmark of a cover-letter writing task. Everything must be invented.

Rules:
- Invent every company and workplace detail. Never use a real company or real person's name.
- Do not mention or reproduce any real job advert, CV or document.
- Use English matching the slot's `locale` (`uk` = British spelling, `us` = American spelling).
- Write a realistic job advert of 140-220 words for the supplied role, company, sector and contract type.
- Every keyword in the slot's `required_keywords` list must appear verbatim, with the exact spelling and capitalisation supplied. Use each keyword naturally at least once.
- Include the supplied company name, location, contract type, rate or salary, responsibilities and requirements.
- Do not use placeholder words such as TODO, TBD, [Company] or PLACEHOLDER.
- Return only one JSON object, with no markdown fences and no commentary.

Return this exact JSON shape:
{
  "job_description": "the complete synthetic job advert text"
}
