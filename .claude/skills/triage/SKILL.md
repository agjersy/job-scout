---
name: triage
description: Review job-scout leads against the owner's profile, record a short fit assessment with supporting fact ids and gaps on each lead, and shortlist or dismiss them with the owner.
---

# /triage: review leads against the profile

Owner's input: $ARGUMENTS (which leads: "top 10", a company, a lead id; default: the new leads scoring 60 or more)

Follow job-scout's `AGENTS.md`. With resume-builder, the builder's rules apply too: no new facts, respect every guardrail, never
write a banned term.

For each lead (`scripts/jobs list`, then `scripts/jobs show <lead>`):
1. Read the posting's requirements. Separate must-haves (required, minimum, "you have") from nice-to-haves.
2. Map each must-have to profile facts (`profile/accomplishments.yaml`, `skills.yaml`, `identity.yaml`; `local/profile/` wins) by
   id. Start from the lead's `matched_facts`, but check them: a tag match is a hint, not proof. Read each fact's guardrails, and
   don't count a fact the guardrails rule out (e.g. "led" when the fact says "supported").
3. Decide the fit:
   - **strong**: every must-have is covered by an approved fact.
   - **possible**: most are covered; the gaps could be bridged or are soft.
   - **weak**: core requirements are missing.
4. Record it (the note survives later searches):
   ```
   scripts/jobs triage <lead> --fit strong|possible|weak --by claude \
     --note "<one or two sentences citing the posting and fact ids>" --fact <id> --fact <id> --gap "<missing requirement>"
   ```
   The note may cite only the posting and the profile. Say gaps plainly; never imply experience the profile doesn't show.
5. With the owner: `scripts/jobs shortlist <lead>` or `scripts/jobs dismiss <lead>`. Don't dismiss on your own.

Finish with a short table: lead, fit, the main supporting facts, the main gaps. For shortlisted leads, offer
`scripts/resume new --lead <lead>` and then `/tailor`. Missing facts the owner confirms go into the profile through the builder's
rules (as `status: draft` unless the owner gives the exact wording).
