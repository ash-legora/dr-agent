# Verification: Source Quality & the Adversarial Loop

## Source-quality rubric

Rank sources when weighing corroboration. Higher tiers override lower ones on conflict.

1. **Primary** — original research papers, official documentation, standards, regulatory
   filings, court records, first-party data, datasheets. Strongest.
2. **Reputable secondary** — established news orgs with editorial standards, recognized
   domain experts, peer-reviewed reviews, well-maintained reference works.
3. **Aggregators / encyclopedic** — useful for orientation and for finding primary
   sources, but cite the primary source they point to, not the aggregator.
4. **Community / anecdotal** — forums, Q&A, social posts. Valuable for lived experience
   and edge cases; never sufficient alone for a factual claim.
5. **SEO / promotional / unattributed** — treat as a lead to verify, not as evidence.

Red flags that drop a source a tier: no date, no author, circular sourcing (everyone
cites one origin), content that contradicts primary data, obvious commercial incentive.

## Recency

For anything time-sensitive (prices, versions, leadership, statistics, "current best"),
prefer sources from the last 12–24 months and state the as-of date. Today's date is
recorded in the Trace at Step 0 — compare against it.

## Confidence levels

- **High** — 2+ independent reputable/primary sources agree, and the claim survived
  adversarial verification.
- **Medium** — single reputable source, or minor disagreement among sources.
- **Low** — single weak source, dated, or contested. Present with explicit caveat.

Never round confidence up. A medium-confidence answer presented as high is the most
damaging failure mode of research.

## The adversarial verification loop (Step 4)

For each load-bearing claim:

1. Spawn a skeptic subagent prompted to refute it (see `subagent-contract.md`).
2. If the skeptic confirms → mark **confirmed**, raise confidence.
3. If the skeptic refutes → drop or correct the claim; chase the better source.
4. If the skeptic is uncertain → keep the claim but mark **low confidence** and surface
   the uncertainty in the report.

For especially pivotal claims, spawn 2–3 skeptics with different lenses (was the source
misread? is it outdated? does a more authoritative body disagree?) and require a majority
to confirm. Record every verdict — including refutations — in the Research Trace.
