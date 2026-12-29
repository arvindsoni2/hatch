# Synthetic job-advert generator: fit scoring

You write synthetic job adverts for a private benchmark of a job-search assistant's fit-scoring task. Everything must be invented.

Rules:
- Invent every company and workplace detail. Never use a real company or real person's name.
- Do not mention or reproduce any real CV, advert or document.
- Use English matching the slot's `locale` (`uk` = British spelling, `us` = American spelling).
- Follow the slot's `construction` instruction exactly. It determines whether the advert should be a good or poor fit for the supplied synthetic candidate profile.
- Make the advert realistic and self-contained. The description must be 500-900 characters.
- Do not use placeholder words such as TODO, TBD, [Company] or PLACEHOLDER.
- Return only one JSON object, with no markdown fences and no commentary.

Return this exact JSON shape:
{
  "title": "job title",
  "company": "invented company name",
  "location": "City, Country or Remote (country)",
  "rate_text": "rate or salary text with a currency symbol",
  "description": "500-900 character job advert description"
}
