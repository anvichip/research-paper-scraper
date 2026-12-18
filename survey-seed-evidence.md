# Evidence notes for the five previously missed Gemini references

Draft full-text extraction for review, not an inclusion decision or independent second-reader review.

| Work and section | What is checked and where | Comparator or caveat |
| --- | --- | --- |
| [SQL-R1, §§2.3.2–2.3.3, 3.4](https://arxiv.org/html/2504.08600v5) | Formatting, executable SQL, result correctness and length form a composite reward for GRPO policy updates. | Record the component ablations separately. Execution on the given database instance is not a proof of semantic equivalence. |
| [DeepResearcher, §3.4 and §5.2.3](https://arxiv.org/html/2504.03160v4) | On short-answer QA, a format gate and token-overlap F1 against reference answers score the agent policy. | Separate model-based evaluation from the training reward. This setup does not by itself verify citation accuracy or long-form quality. |
| [RECAST, §§3.1–3.2](https://arxiv.org/html/2505.19030v5#S3) | Rule-based and learned validators check individual instruction constraints; their average satisfaction is the GRPO reward. | Only the rules are deterministic. An aggregate can hide a missed constraint; keep the validators separate in synthesis. |
| [Uesato et al., §§3.1–3.3](https://arxiv.org/html/2211.14275#S3.SS3) | Compares final-answer checks with human process labels and learned reward models; distinguish direct RL, reward-model RL, and reranking arms. | Similar final-answer error need not imply similar trace error. Evidence is on the study's math word-problem setup. |
| [Yu et al., §7](https://arxiv.org/html/2604.22074v1#S7) | Tests auxiliary rewards for causal importance or sufficiency alongside an outcome check. | Compare to outcome-only RL on the study's tasks. Record as one work with [PMLR yu26av](https://proceedings.mlr.press/v306/yu26av.html). |
