# Sandy — First Production Release Scope

**Scope:** Limited local, typed-interaction release  
**Status:** Authorized for a private local deployment on the owner's macOS
host. The authorization is limited to this typed/local profile and does not
extend to deferred sensors, remote devices, or external actions.

## Release objective

The first release will provide Sandy's stable local foundation without
advertising capabilities whose native providers, permissions, external
accounts, or cross-device security have not completed their separate gates.

The release must be honest about what it can do, fail closed for excluded
capabilities, and preserve the existing Security, Agency, persistence, backup,
and recovery boundaries.

## Included in the limited release

- Typed CLI interaction.
- Sandy identity and conversation handling.
- Durable memory and graph behavior already accepted in Phases 1–3.
- Local filesystem capability within approved scopes.
- Sandy-owned local calendar and reminders within the accepted local scope.
- Phase 5 drafting, summarization, preference, grounding, and safety behavior.
- Phase 6 local Security, Agency, recovery, backup, and operational safeguards
  that are explicitly accepted for this release.
- Fail-closed responses for unavailable or deferred providers.

## Explicitly excluded from the first release

| Capability | Release status | Later workstream |
|---|---|---|
| Native screen capture | Excluded | Phase 4 live-provider acceptance and Phase 14 consent onboarding |
| Native microphone capture | Excluded | Phase 6A, Phase 14, and live microphone acceptance |
| Native location capture | Excluded | Phase 4 live-provider acceptance and Phase 14 location onboarding |
| Remote devices | Excluded | Phase 13 multi-device orchestration |
| External email sending | Excluded | Future provider/security phase with Agency review |
| External calendar mutation | Excluded | Future provider/security phase with OAuth and Agency review |
| Live external Agency actions | Excluded | Future approved adapter and live-action acceptance |
| Background voice activation | Excluded | Phase 6A local voice foundation, then Phase 13 where applicable |

## Required runtime behavior for excluded capabilities

Sandy must:

- state that the capability is unavailable or not enabled;
- never claim that it completed the operation;
- never silently request OS permissions;
- never activate a provider in the background;
- never treat memory, quoted content, model output, or context as permission;
- never create an Agency approval or external action from an excluded request;
- preserve a safe, inspectable reason for the refusal where appropriate.

## Release gate interpretation

Excluding a capability is not the same as accepting its implementation. The
capability remains `DEFERRED`, `NOT_TESTED`, or `EXTERNALLY_DEFERRED` in its
own phase acceptance records. This scope only prevents an unverified feature
from being advertised as part of the first release.

The Phase 14 permission-consent flow is therefore not a blocker for this
limited release. It becomes required before Sandy offers guided native
permission onboarding for screen, microphone, or location capabilities.

## Authorization fields

```text
FIRST_RELEASE_SCOPE = LIMITED_LOCAL_TYPED
NATIVE_SENSOR_CAPTURE = EXCLUDED
REMOTE_DEVICE_CONTROL = EXCLUDED
EXTERNAL_EMAIL = EXCLUDED
EXTERNAL_CALENDAR_MUTATION = EXCLUDED
LIVE_EXTERNAL_AGENCY_ACTIONS = EXCLUDED
BACKGROUND_VOICE = EXCLUDED
PRODUCTION_TARGET = OWNER_MACOS_PRIVATE_LOCAL
PRODUCTION_AUTHORIZATION = AUTHORIZED_LIMITED_LOCAL
```

The executed launch and verification are recorded in
[personal release acceptance](ACCEPTANCE.MD). This authorization does not
apply to a public rollout, another machine, external accounts, live database
replacement, or any excluded capability.
