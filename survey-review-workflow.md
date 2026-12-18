# Survey review workflow

The 261 Gemini/Sol queue is frozen as the earlier ranked review release. An empty model tier is not a rejection. The 50-paper rejection spot check covered explicit Sol exclusions only; it is not a validation of unassessed records. The separate supplement lists plausible historical and known-gap leads, not final inclusions. Verify the final scope against the survey manuscript before recording a decision.

## How to review a paper

1. Verify the original full text, arXiv/proceedings identity and first public version (cutoff 2026-11-30 UTC for these snapshots).
2. Mark the stage: generator policy training, reward/verifier training, inference selection, or evaluation only. Do not treat a verifier trained solely for inference reranking as a generator policy update.
3. Record specifically what is checked, source of truth, reward form, and what parameters/process are updated. Separate learned proxy, programmatic, and human signals rather than equating all of them.
4. Record a section/table pointer, comparator, finding, and limitation. Distinguish evidence about training from claims based only on inference experiments.
5. Record include / comparator / exclude / unclear, and one sentence of rationale. A second reader resolves borderline cases and disagreements. The release deliberately leaves human fields blank.

## Review order

- Use the supplement to check older mechanism-rich papers and the five previously missed benchmark leads first. Do not assume all five are primary.
- Use the older joint-model queue to locate papers faster, not as a proxy for certainty. Preserve exact model provenance.
- Use the fresh holdout to identify retrieval blind spots. It is deliberately enriched for underrepresented topics and mixes some historical proxies; excluding its three controls from the denominator does not make it a global recall estimate.
- Reconcile cross-source IDs before combining releases. A new retrieval hit or an exact-ID recovery is not a new shortlist decision.

## Calibration examples

- [Math-Shepherd v2](https://arxiv.org/abs/2312.08935v2), §3.5 separates stepwise PPO from inference reranking. The earlier first-public year does not establish that its training section was already in v1.
- [WebRL](https://arxiv.org/abs/2411.02337) uses a learned task-completion reward for policy updates; [WebGPT](https://arxiv.org/abs/2112.09332) is a human-preference comparison and its best reported setup used rejection sampling.
- [Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168) is an inference-reranking precursor, not generator RL post-training.
- [Outcome Rewards](https://proceedings.mlr.press/v306/yu26av.html) is the same work as [arXiv:2604.22074](https://arxiv.org/abs/2604.22074); count one work.
