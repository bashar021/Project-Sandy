# Phase 6A2 plan

## Implementation status

The repository-safe foundation is implemented. The phase itself remains open:
live wake-word/background listening, barge-in audio integration, and local
sensor onboarding are not enabled or accepted.

1. Reconcile Phase 6A evidence and Phase 14 consent requirements.
2. Decide whether wake-word/background operation is acceptable on each target
   platform; reject unsupported modes rather than emulating them.
3. Add each local sensor only through existing Phase 4 contracts and bounded
   sessions.
4. Test revocation, privacy, resource limits, and safe degradation.
5. Obtain separate live approvals and acceptance evidence per sensitive source.

The first implementation slice may define deny-by-default contracts and
deterministic lifecycle tests. No provider activation, OS permission request,
background recording, wake-word listening, or sensor acquisition may begin
until Phase 6A and the applicable permission design are accepted.

## Initial implementation slice

- `AdvancedLocalCapabilityController`: independent consent, Security,
  permission, and bounded-session gates.
- `BargeInController`: explicit speaking/interruption/draining/cancellation
  lifecycle without touching audio devices.
- `SensorOnboardingRequest`: provenance-bearing handoff contract to existing
  Phase 4 acquisition gates; blocked requests perform no acquisition.
- Kernel registration is disabled by default and does not activate providers.
