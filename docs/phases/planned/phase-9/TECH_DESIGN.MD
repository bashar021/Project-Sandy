# Phase 9 Technical Design — Life Intelligence

## Implementation objective

Compose memory, context, communication, action, planning, research, and
learning into privacy-preserving life coordination without creating a new
personal truth store.

## Components

```text
LifeEvidence → RoutineService / StateService / RelationshipService
 → LifeOperations → Goal/LifeDirectionService → LifeArchive
 → ChiefOfStaffCoordinator → Phase 6 proposal bridge
```

## Required data model

`RoutineModel`: trigger, steps, duration, flexibility, exceptions,
importance, confidence, source, status, and user controls.

`PersonalState`: signals, source, time, expiry, sensitivity, confidence, and
non-diagnostic interpretation.

`RelationshipContext`: canonical person, relationship, boundaries, history,
preferences, uncertainty, and scope.

`LifeOperation`: objective, timing, dependencies, cost/risk, approval,
executor proposal, and verification.

`LifeGoal`/`LifeArchive`: values, horizon, milestones, progress, reviews,
timeline, chapters, lessons, retention, export, correction, and deletion.

## Implementation order

Privacy/life-domain contracts; routine recognition; personal state; relations;
household operations; travel; goals; archive; chief-of-staff coordination;
Phase 6 handoff and closure.

## Agent constraints

Do not diagnose, infer private relationships as fact, turn patterns into
commands, silently change goals, expose unrelated history, or execute life
operations directly.

## Required tests

Routine confirmation/correction/pause, state expiry, health-boundary,
relationship isolation, stale travel data, failed delivery, changed goals,
archive export/delete, proactive suppression, and action handoff.

## Definition of done

Life views are evidence-backed, privacy-scoped, correctable, and separate from
execution; full Phase 1–8 regression and manual exit pass.
