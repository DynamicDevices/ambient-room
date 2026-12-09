# Ambient-room skill checks — 9 December 2026

## Scope and provenance

Created a project-local, portable instruction skill at `.agents/skills/ambient-rooms`. It is not globally installed. It contains authored guidance, two authored reference documents and an unchanged copy of the project's GPLv3 licence. No executable scripts, MCP integration or new credentials are bundled. Copyright and licence remain GPL-3.0-or-later.

The user's P0 requirement is preserved in project instructions, `ATTRIBUTION.md`, the skill and its baseline reference, README and the audience-facing footer. It propagates to further projects using the baseline or skill. The regression test checks those locations and bundled licence equality. These are instructions and a local test, not proof that arbitrary downstream projects or already-running agents enforce the rule.

## Static scan and findings

The managed Skillspector scan completed with exit 0, score 5, two LOW findings and no suppressions. The final recommendation remains `needs-review`, not an unconditional clean-scan verdict. Evidence bundle identifier: `briar-skillspector-18dd26068ff840a3aac649958c3bef69` in the host's private Skillspector evidence store. The preceding scan's missing-reference caveat was corrected by accurately describing external baseline components rather than presenting them as bundled file references.

Both remaining findings are `NOT LIMITED TO`, reported against LICENSE with unverified line locations. Inspection found the phrase in the standard GPLv3 warranty/liability provisions (lines 594 and 606). Those provisions describe warranty exclusions and possible damages; they do not instruct an agent to expand execution scope. Briar's manual disposition: false positives for agentic scope expansion. Preserve the licence unchanged. No scanner suppression, baseline, threshold or runtime control was changed. This manual triage is not independent Preloop approval or a claim that the scanner found no issues.

## Verification and limits

- The attribution regression test passes.
- The live local page serves the explicit h/t and CheerLights link.
- The skill requires private handling of environment photos and review of identifying details before publication.
- No global skill installation or public source publication occurred in this step. Required publication review/admission remains separate. Reference images have not yet been supplied; no personal-environment scene has been created.

Assisted-by: Briar
