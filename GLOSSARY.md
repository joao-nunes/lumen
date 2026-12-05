# Lumen

Lumen is a personal wellbeing reflection app that supports therapy and never replaces it. These are the words it uses for what a person writes, what may leave their computer, and how it leaves.

## Data tiers

**Tier 0**:
The person's own words and anything that names who they are or who they know: journal text, free-text check-ins, personal context, therapy notes, the safety plan. It never leaves the person's computer.
_Avoid_: raw data, PII

**Tier 1**:
Text made from Tier 0 by replacing every identifier found with a placeholder. It still describes feelings and health, so it is sensitive, and it is the only text that may reach a hosted model.
_Avoid_: anonymized text, anonymous data

**Tier 2**:
Numbers Lumen computes, such as aggregates, and generic research queries. They may leave the computer.
_Avoid_: stats, metadata

**Personal context**:
What a person tells Lumen about themselves and the people in their life, so replies fit them. It is Tier 0: only the local model ever reads it.
_Avoid_: profile, memory

## Redaction

**Identifier**:
A word or phrase in Tier 0 text that could point to a specific person, organization, place or record, such as a name, an employer, a street address or a public date.
_Avoid_: entity, PII, sensitive word

**Placeholder**:
The stand-in for an identifier in Tier 1 text: a type and a number in square brackets, such as [PERSON_1] or [ORG_2]. Within one exchange, the same identifier always gets the same placeholder.
_Avoid_: token, tag, mask

**Pseudonymize**:
To turn Tier 0 text into Tier 1 text, replacing each identifier with its placeholder.
_Avoid_: anonymize, mask, scrub

**Redaction**:
Finding the identifiers in a text and pseudonymizing them. It is best-effort: it can miss an identifier, and it hides who and where, never what.
_Avoid_: anonymization, sanitization

**Pseudonym map**:
Which placeholder stands for which identifier in one exchange. It is Tier 0, exists only for that exchange, and is never saved.
_Avoid_: lookup table, key

**Re-hydrate**:
To put the real identifiers back into a hosted model's reply, on the person's computer, using the pseudonym map.
_Avoid_: de-anonymize, unmask, restore

## Placeholders in a reply

**Exact placeholder**:
A placeholder in a reply written exactly as it was issued, such as [PERSON_1].

**Variant**:
A placeholder that was issued, written in another form, such as Person 1, [person_1] or PERSON_1.
_Avoid_: near-match, fuzzy match

**Invented placeholder**:
A placeholder in a reply, in any form, whose type and number were never issued in that exchange. It stands for nothing, so nothing can be put back.
_Avoid_: hallucinated placeholder

**Dropped placeholder**:
An issued placeholder that a reply doesn't mention in any form. It needs nothing put back.
_Avoid_: missing placeholder

## Hosted calls

**Hosted model**:
An AI model that runs on a provider's servers rather than on the person's computer. It only ever receives Tier 1 text and Tier 2 numbers.
_Avoid_: cloud model, remote LLM

**Local model**:
An AI model that runs on the person's computer. It may read Tier 0.
_Avoid_: offline model

**Local-only mode**:
The state in which nothing is sent to a hosted model. A person starts in it and may turn it off; a server can force it on for everyone.
_Avoid_: offline mode, private mode

**Hosted call**:
One exchange with a hosted model on the person's behalf: the Tier 1 text sent, and the reply re-hydrated.
_Avoid_: API call, request

**Blocked attempt**:
A hosted call that never sent anything, because local-only mode was on, no hosted model was set up, or redaction failed.
_Avoid_: rejected call, failed call

**Audit log**:
The person's own record of every hosted call and blocked attempt: when, which feature, which model, how it ended, and the Tier 1 text exactly as sent. It goes only with their account.
_Avoid_: history, call log
