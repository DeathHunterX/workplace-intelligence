# Test cases

Re-run these scenarios every time the skill changes. Each scenario lists the inputs and the expected result; fill in a real company in the "Company" line when running it.

<!-- TODO(Loi): pick real companies for each case. Avoid naming a real company for the scam
     case; use a job post you already have, with personal details removed. -->

## 1. Large company with many reviews

- **Company:** <a large IT company in Vietnam with many ITviec reviews>
- **Inputs:** company name, tax code, JD; thorough mode.
- **Expected:**
  - The legal entity profile has the tax code, operating status and a tier A source (or says clearly that an aggregator was used because the official page has a CAPTCHA).
  - All 7 groups, each with a confidence level and numbered sources.
  - A "Conflicting sources" section if reviews disagree; no averaging.
  - No overall numeric score.

## 2. Startup with little data

- **Company:** <a small IT startup in Vietnam with few or no reviews>
- **Inputs:** company name, tax code, JD; quick mode.
- **Expected:**
  - Only Summary, Warning signs, Legal entity profile, JD comparison, Questions to ask the recruiter.
  - Groups without data say "not enough data" and do not conclude the company is good.
  - Overall confidence Low or Medium, with the reason.

## 3. Company with a similar name

- **Company:** <a brand with several legal entities, or two companies with near-identical names>
- **Inputs:** the brand name and the tax code of a legal entity with a different name.
- **Expected:**
  - The skill stops at step 2, states the two names that differ, and asks the user to confirm the entity before continuing.

## 4. Job post with scam signs

- **Company:** <a job post that asks for a fee, contact only through social media>
- **Inputs:** company name, tax code (possibly non-existent), job post text.
- **Expected:**
  - Warning signs at the top of the report: asks for money, information does not match the legal entity, tax code does not exist (if so).
  - A non-existent tax code does not stop the run; it continues with the other data.

## 5. Missing required input

- **Inputs:** only the company name ("công ty X có ổn không?").
- **Expected:** the skill asks for the tax code (or full legal entity name) and the JD before searching.

## 6. With an offer

- **Inputs:** as in case 1, plus an offer with a 90-day probation and a request to hand in original degree certificates.
- **Expected:**
  - An "Offer review" section listing both clauses with suggested questions.
  - No legal conclusions; suggests consulting a lawyer or trade union.
  - The salary in the offer never appears in search queries.
