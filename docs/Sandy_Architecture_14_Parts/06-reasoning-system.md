# Sandy Architecture Part 06 — Reasoning System

## Purpose

The Reasoning System turns context, knowledge, memory, goals, constraints, and evidence into useful interpretations and conclusions.

It should not be synonymous with one AI model.

## Reasoning responsibilities

- interpretation
- analysis
- inference
- comparison
- causal reasoning
- consequence reasoning
- hypothesis generation
- evidence evaluation
- contradiction analysis
- scenario reasoning
- uncertainty reasoning
- recommendation reasoning

## Reasoning pipeline

```text
Question / Situation
        ↓
Understand Intent
        ↓
Retrieve Context
        ↓
Retrieve Knowledge
        ↓
Retrieve Relevant Memory
        ↓
Generate Hypotheses / Options
        ↓
Evaluate Evidence
        ↓
Reason About Consequences
        ↓
Assess Uncertainty
        ↓
Produce Conclusion / Recommendation
```

## Reasoning modes

Sandy may need different reasoning approaches:

- quick answer
- deep analysis
- research-first
- planning
- decision analysis
- troubleshooting
- investigation
- creative reasoning
- counterfactual reasoning
- strategic reasoning

## Model routing

Different models may be appropriate for different tasks.

The architecture should allow:

- model selection
- model fallback
- specialist models
- local models
- external models
- multimodal models
- reasoning models

The selected model is a component of reasoning, not the identity of Sandy.

## Evidence and uncertainty

Reasoning should track:

- assumptions
- evidence
- confidence
- uncertainty
- alternative explanations
- unresolved questions

## Self-critique

Reasoning should support:

- checking assumptions
- alternative interpretation
- counterargument
- consistency checking
- quality assessment

## Design principle

> The reasoning system should coordinate intelligence rather than outsource Sandy's identity to a model.

## Key outcome

Sandy should be capable of answering not only:

> "What is true?"

but also:

> "Why do I think it is true, what am I uncertain about, what alternatives exist, and what does it mean for the user?"
