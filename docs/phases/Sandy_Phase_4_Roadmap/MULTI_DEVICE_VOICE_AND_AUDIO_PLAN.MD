# Project Sandy — Multi-Device Voice, Audio, and Remote Capability Plan

**Document role:** Long-term architectural master plan. Local voice delivery is
planned separately in
`docs/phases/Sandy_Phase_6A_Roadmap/`; distributed device orchestration is
planned in
`docs/phases/Sandy_Phase_13_Roadmap/` and its master architecture is maintained
in `docs/phases/MULTI_DEVICE_SANDY_Roadmap/`. This document does not authorize
implementation, live capture, or production deployment.

## 1. Product requirement

Sandy must behave as one personal assistant that remains available across the
user's devices, including laptops, desktops, phones, tablets, and smartwatches.

The user must be able to speak to Sandy from one device and request a bounded
capability on another trusted device.

Examples:

```text
Sandy, start recording from my office desktop.
Sandy, use the USB microphone on my laptop.
Sandy, record from this device for five seconds.
Sandy, stop recording on my phone.
Sandy, ask me which microphone to use.
Sandy, find Project Alpha on Google.
```

Sandy must resolve the requesting device, target device, target capability, and
specific sensor or microphone without silently guessing or switching to an
unapproved device.

## 2. Product aim

The aim is to provide a natural, voice-first, multi-device Sandy experience
while preserving one trusted identity, one Security authority, one Agency
boundary, one persistence authority, and one auditable evidence model.

Sandy should feel like one assistant everywhere, but every device must retain
explicit identity, capability, permission, provenance, and lifecycle boundaries.

The system must scale from one local Mac to a network of trusted computers,
mobile devices, tablets, Bluetooth accessories, and smartwatches without
turning every device into an independent authority.

## 3. Non-negotiable principles

1. Voice is an input channel, not a second authorization system.
2. Wake-word detection is not user authentication.
3. A transcript is untrusted until it passes the normal ingress and trust rules.
4. Sensor observations never become approvals or executable instructions.
5. Only the existing Sandy Security and Agency services authorize actions.
6. Only authorized, bounded sessions may capture audio, screen, camera, or location data.
7. A device or microphone may not be silently substituted after authorization.
8. Device names, hostnames, IP addresses, and Bluetooth names are not identities.
9. Unknown external effects remain unknown; Sandy must not blindly retry or replay.
10. Raw audio, screen data, and precise location are not written to general logs.
11. Provider registration is passive and must not begin capture automatically.
12. Phase 1–6 behavior must remain compatible throughout this work.

## 4. Target architecture

```text
Voice or typed request on Device A
             ↓
Authenticated device ingress
             ↓
Sandy authority/runtime
             ├── Identity
             ├── Security
             ├── Persistence
             ├── Agency
             ├── Device Registry
             ├── Intent Router
             └── Current Situation
             ↓
Capability and target resolution
             ↓
Bounded remote session
             ↓
Device B native provider
             ↓
Observation or artifact
             ↓
Validation, provenance, freshness, and cleanup
             ↓
Context State or user response
```

The recommended operating model is:

```text
one trusted Sandy authority
+ many trusted companion and sensor devices
```

Devices may remain active simultaneously, but active presence does not give a
device authority to approve or dispatch external actions.

## 5. Device roles

### 5.1 Authority host

The authority host owns:

- Sandy identity;
- Security decisions;
- durable memory and preferences;
- Agency plans, approvals, dispatch, and outcomes;
- runtime ownership and generation fencing;
- recovery and audit state.

The authority host may be a laptop, desktop, phone, or another supported host,
but the active authority must be explicit and durable.

### 5.2 Companion/control device

A companion device provides:

- typed or voice interaction;
- notifications;
- approval confirmation;
- local display and status;
- optional local sensor capabilities.

It may request an operation but cannot authorize itself or bypass the authority
host.

### 5.3 Sensor/observation device

A sensor device provides:

- microphone audio;
- screen capture;
- camera images;
- location;
- environmental observations.

Its output is untrusted evidence with provenance. It does not gain execution
authority from producing an observation.

### 5.4 Smartwatch

A smartwatch is initially a companion or sensor device. It may provide voice
input, short audio capture, notifications, approval confirmation, or location
where the platform permits it. It should not independently host Sandy's full
authority, persistence, or Agency system in the first implementation.

## 6. Identity and trust model

The following identities must remain separate:

```text
Sandy identity       sandy-primary
Device identity      device-uuid
Installation identity installation-uuid
Runtime identity     runtime-uuid
Interaction session  session-uuid
Capture session      capture-session-uuid
Correlation ID       trusted internal request identifier
```

### 6.1 Device record

Each registered device should contain:

- device ID;
- installation ID;
- platform and device class;
- display name and user aliases;
- public key or equivalent trusted identity;
- registered capabilities;
- trust state;
- last-seen time;
- creation and revocation timestamps;
- current runtime generation where applicable.

### 6.2 Device lifecycle

```text
DISCOVERED
→ PAIRING_REQUIRED
→ PAIRED
→ TRUSTED
→ SUSPENDED
→ REVOKED
```

New devices require explicit user-controlled pairing. Network visibility,
Bluetooth pairing, or knowledge of the Sandy identity is not sufficient trust.

## 7. Device transport

Introduce one provider-neutral transport boundary. The first implementation may
use local IPC or a local trusted transport, but the contract must support future
LAN, Bluetooth, phone, and remote-device transports.

```text
DeviceTransport
    ├── local IPC
    ├── localhost socket
    ├── LAN transport
    ├── Bluetooth transport
    ├── mobile companion channel
    └── future remote transport
```

Every message envelope should contain:

```text
message_id
sender_device_id
receiver_device_id
sandy_identity
session_id
correlation_id
message_type
created_at
expires_at
payload
signature or authenticated channel binding
```

Transport payloads remain untrusted until authentication, schema validation,
authorization, and freshness checks complete.

## 8. Capability registry

Capabilities are registered per device, not globally:

```text
device-laptop:
    audio.capture
    screen.capture

device-phone:
    audio.capture
    location.observe
    notification.display

device-watch:
    audio.capture
    approval.confirm
    notification.display
```

A capability grant must bind to:

```text
Sandy identity
+ requesting principal
+ requesting device
+ target device
+ capability
+ target sensor
+ scope
+ duration
+ policy version
+ session ID
```

## 9. Device and microphone resolution

### 9.1 Target-device resolution

Requests must support:

```text
this device
my phone
my office desktop
device B
the laptop
the device in the office
```

Resolution should use trusted device aliases and current device context. If the
request is ambiguous, Sandy must ask a clarification question.

### 9.2 Microphone resolution

The selection policy is:

```text
explicit microphone named
        ↓
saved preferred microphone for the target device and scope
        ↓
operating-system default microphone
        ↓
ask the user
        ↓
fail safely
```

If the selected microphone disappears, Sandy must not silently choose another
microphone.

### 9.3 Multiple-device clarification

Example:

```text
User: Start recording from my desktop.

Sandy: I found three microphones on the desktop:
1. Built-in Microphone
2. AirPods Pro
3. USB Studio Microphone

Which should I use?
```

## 10. Scoped microphone preferences

Support preferences such as:

```text
Use the USB microphone on this laptop.
Always use this headset on my desktop.
Use the default microphone this time.
Ask me every time.
```

The default scope is target-device-specific:

```text
device = office-desktop
capability = audio.capture
microphone = usb-mic-2
preference = explicit
```

Cross-device preferences require explicit wording and must never expand the
authorized capture scope silently.

Preference changes use the existing preference lifecycle: propose, confirm,
correct, reset, and preserve explicit current-turn overrides.

## 11. Remote capture-session contract

```text
CaptureSession
    session_id
    sandy_identity
    requesting_device_id
    recording_device_id
    source_device_id
    microphone_id
    capability
    authorization_scope
    maximum_duration
    started_at
    expires_at
    cancellation_state
    permission_state
    artifact_policy
    provenance
    termination_status
```

Session lifecycle:

```text
REQUESTED
→ TARGET_RESOLVED
→ MICROPHONE_RESOLVED
→ APPROVAL_REQUIRED
→ APPROVED
→ STARTING
→ RECORDING
→ STOPPING
→ COMPLETED
→ ARTIFACT_DELETED
```

Failure states include:

```text
DEVICE_OFFLINE
MICROPHONE_UNAVAILABLE
PERMISSION_DENIED
PERMISSION_REVOKED
SESSION_EXPIRED
CANCELLED
UNKNOWN_TERMINATION
PROVIDER_FAILED
```

## 12. Voice interaction architecture

```text
Microphone on current device
        ↓
Local wake-word detector or push-to-talk
        ↓
Bounded command capture
        ↓
Speech-to-text provider
        ↓
Transcript trust boundary
        ↓
Intent router
        ↓
Capability/security policy
        ↓
Answer, clarification, or approval
```

Voice modes:

1. Conversation and questions.
2. Safe read-only capability requests.
3. Sensitive or mutating requests requiring normal approval.

Wake-word detection must not be treated as identity authentication. Ambient or
unknown-speaker speech cannot create approvals, memories, preferences, or
external actions.

## 13. Natural-language intent routing

The router should recognize variations of:

- “Hi Sandy.”
- “What time is it?”
- “What is on my calendar?”
- “Find XYZ on Google.”
- “Search my files for the report.”
- “Start recording from my desktop.”
- “Use the USB microphone.”
- “Stop recording on my phone.”
- “Take a screenshot.”
- “Send this message.”

The model may assist with interpretation, but it must produce a structured
intent. It must not directly invoke a provider, create an approval, or dispatch
an Agency action.

## 14. Audio provider architecture

The shared layer remains provider-neutral:

```text
AudioSourceProvider
        ↓
AudioProviderRouter
        ↓
AudioObservationService
        ↓
Context State
```

Concrete providers may include:

```text
MacOSAudioProvider
WindowsAudioProvider
LinuxAudioProvider
IOSAudioProvider
AndroidAudioProvider
WatchAudioProvider
BluetoothAudioProvider
RemoteAudioProvider
```

The first concrete provider may be macOS, but it must implement the complete
device-aware contract rather than adding macOS assumptions to shared models.

## 15. Audio artifacts and transcription

An accepted audio artifact must preserve:

- artifact ID;
- source device ID;
- microphone ID;
- provider ID;
- format;
- start and end timestamps;
- duration;
- capture session ID;
- provenance;
- termination evidence;
- retention/deletion state.

Speech transcription remains separate from audio capture and must preserve:

- transcript or explicit unknown/unsupported result;
- confidence or unknown confidence;
- language;
- transcription timestamps;
- speaker candidate without verified identity;
- ambient/background possibility;
- source artifact ID;
- provider provenance.

## 16. Security and privacy requirements

Sensitive capabilities require explicit policy and, where required, user
approval on a trusted device.

The authority chain is:

```text
Authenticated ingress
    ↓
Intent normalization
    ↓
Target/device resolution
    ↓
Capability resolution
    ↓
Risk classification
    ↓
Permission check
    ↓
Approval if required
    ↓
Bounded session
    ↓
Validated evidence
```

The system must not:

- record without an authorized session;
- upload raw audio by default;
- record indefinitely in the background;
- treat ambient speech as a command;
- use a transcript as approval;
- reveal private context on an untrusted device;
- silently select a replacement microphone;
- claim recording stopped without termination evidence.

## 17. Offline and failure behavior

If the target device is offline:

```text
Device B is unavailable. I have not started recording.
```

If the selected microphone disappears:

```text
The selected USB microphone is no longer connected. I did not switch microphones.
```

If cancellation cannot be confirmed:

```text
The stop request was sent, but recording termination could not be confirmed.
The result is unknown.
```

No blind retry, replay, or automatic compensation is permitted for an unknown
recording effect.

## 18. Implementation stages

### Stage 1 — Device identity and registry

Implement device and installation identity, trusted registration, revocation,
platform metadata, aliases, capability inventory, and online/offline state.

Acceptance:

- duplicate or spoofed device identity is rejected;
- revoked devices cannot submit capability requests;
- device records survive restart;
- identity is distinct from runtime and Sandy identity.

### Stage 2 — Pairing and transport envelope

Implement explicit pairing and the provider-neutral authenticated transport
envelope. Begin with a local transport suitable for deterministic testing.

Acceptance:

- unpaired devices cannot send trusted requests;
- messages are bound to sender, receiver, session, and expiry;
- replayed or expired envelopes are rejected;
- transport payloads do not bypass Security.

### Stage 3 — Capability advertisement and resolution

Implement per-device capabilities, target-device aliases, microphone inventory,
and device/microphone resolution.

Acceptance:

- “this device” resolves to the current interaction device;
- explicit target devices resolve correctly;
- ambiguous targets produce clarification;
- unavailable targets fail safely;
- no silent fallback occurs.

### Stage 4 — Scoped preference lifecycle

Integrate device and microphone preferences with the existing preference
lifecycle.

Acceptance:

- save and confirm a preferred microphone;
- correct it;
- reset it;
- preserve explicit current-turn overrides;
- keep device-specific preferences isolated.

### Stage 5 — Remote bounded capture sessions

Implement cross-device capture-session creation, authorization binding,
duration, cancellation, expiry, termination evidence, artifact policy, and
recovery.

Acceptance:

- a trusted device can request capture on another trusted device;
- the target microphone is exact and stable;
- a five-second session expires correctly;
- cancellation reaches the target provider;
- unknown termination remains unknown;
- artifacts are cleaned according to policy.

### Stage 6 — Voice ingress and wake-word boundary

Implement bounded voice interaction, wake-word/push-to-talk modes, transcript
trust classification, source-device binding, and natural-language routing.

Acceptance:

- ordinary voice questions receive answers;
- read-only capabilities route correctly;
- sensitive operations request approval;
- ambient speech cannot create actions;
- model output cannot create authority.

### Stage 7 — macOS microphone provider

Implement the first real native provider with microphone enumeration,
permission state, default/preferred selection, bounded capture, cancellation,
revocation, artifact validation, and registration.

Acceptance:

- real default microphone capture succeeds for the approved duration;
- explicit microphone selection works;
- permission denial and revocation fail safely;
- provider restart produces fresh evidence;
- temporary artifacts are deleted.

### Stage 8 — Additional platform adapters

Add Windows, Linux, mobile, Bluetooth, and watch providers only after the
shared contracts and macOS reference provider are stable.

Each adapter requires platform-specific permission, device, lifecycle, and
live-acceptance evidence. A contract test is not a live-provider pass.

### Stage 9 — Cross-device voice acceptance

Run end-to-end tests where one device issues a voice request and another device
records.

Acceptance:

- target device and microphone are correctly resolved;
- approval is bound to the exact target;
- cancellation and recovery work remotely;
- no duplicate sessions occur after restart;
- provenance identifies both requesting and recording devices.

## 19. Required deterministic test matrix

Tests must cover:

- device registration and revocation;
- pairing and unpaired rejection;
- device alias resolution;
- multiple microphones;
- default/preferred selection;
- unavailable preferred microphone;
- device disconnection;
- transport expiry and replay;
- authorization binding;
- bounded session expiry;
- cancellation race;
- permission denial and revocation;
- provider crash and restart;
- late callback rejection;
- artifact validation and cleanup;
- voice transcript trust;
- ambient speech isolation;
- cross-device session provenance;
- stale-runtime fencing;
- repeated recovery without duplicate sessions;
- no Agency replay for unknown effects.

## 20. Live acceptance procedure

Live tests must be separately approved per capability and device. Each approval
must specify:

- requesting device;
- target device;
- selected microphone or sensor;
- duration;
- permission state;
- data handling;
- retention/deletion policy;
- cancellation and recovery steps.

The first microphone live test is limited to:

```text
one macOS device
one selected microphone
maximum five seconds
isolated temporary data root
no upload
no external action
delete audio after verification
```

## 21. Explicit exclusions

This plan does not initially implement:

- unrestricted background recording;
- automatic microphone substitution;
- continuous cloud audio streaming;
- independent Agency authorities per device;
- autonomous external actions from voice;
- automatic cross-device provider activation;
- smart-home or robotics control;
- production deployment;
- Windows, mobile, or smartwatch live acceptance without the required hosts;
- long-term raw audio retention.

## 22. Definition of done

This work is complete when:

1. Multiple devices have stable identity, trust, registration, and revocation.
2. A trusted device can control a bounded capability on another trusted device.
3. Device and microphone selection is explicit, stable, and auditable.
4. Voice input routes through the existing Security and Agency boundaries.
5. Remote capture sessions support expiry, cancellation, recovery, and cleanup.
6. The macOS reference microphone provider passes deterministic and live tests.
7. Additional platform providers remain isolated behind the same contracts.
8. Cross-device provenance and privacy behavior are verified.
9. No observation or transcript can grant execution authority.
10. All applicable acceptance evidence is recorded separately from owner approval.

Until these criteria are met:

```text
MULTI_DEVICE_VOICE_ARCHITECTURE = IN_PLANNING
REAL_MICROPHONE_ACCEPTANCE = BLOCKED
PRODUCTION_MULTI_DEVICE_CAPABILITY = NOT_AUTHORIZED
```

## 23. Architectural addendum — cross-device readiness rules

This section incorporates the approved multi-device architecture addendum. It
does not authorize live capture, external providers, production deployment, or
autonomous actions.

### 23.1 Separate readiness states

Every device, capability, and platform must report separate states for:

```text
ARCHITECTURALLY_DEFINED
IMPLEMENTATION_READY
PLATFORM_COMPATIBLE
DETERMINISTIC_TESTED
LIVE_ACCEPTED
OWNER_AUTHORIZED
PRODUCTION_ELIGIBLE
```

The following normalized planning statuses are also supported:

```text
IMPLEMENTED_AND_ACCEPTED
IMPLEMENTED_NOT_LIVE_ACCEPTED
PLANNED
DEFERRED_DEPENDENCY
DEFERRED_PLATFORM_CONSTRAINT
UNSUPPORTED_ON_PLATFORM
BLOCKED
NOT_AUTHORIZED
```

These states must never be collapsed into one percentage or one generic
“available” flag. A capability can be architecturally defined and
deterministically tested while remaining not live-accepted and not
production-eligible.

### 23.2 Authority availability and offline behavior

Sandy has one active trusted authority at a time. Automatic authority
migration is excluded from the first implementation.

When the authority is unreachable:

- companion devices may show locally generated unavailable status;
- they must not claim that the authority answered;
- they must not create durable memory, Security decisions, or Agency authority;
- safe local operations may continue only when explicitly supported by policy.

When a target device is unreachable, Sandy must distinguish:

```text
communication failure
≠
confirmed capture termination
```

Each active remote capture session must have a target-local deadline and local
termination control independent of continued authority connectivity. On
reconnection, the authority reconciles session evidence and reports
`CONFIRMED`, `FAILED`, `INTERRUPTED`, or `UNKNOWN` without inventing a result.

### 23.3 Hybrid voice interaction

Each device advertises its supported interaction modes:

```text
hands-free/wake-word
push-to-talk
keyboard or hardware button
typed interaction
```

Sandy must select a mode based on device hardware, operating-system permission,
application lifecycle, user policy, and current availability. Lack of
hands-free support must not prevent push-to-talk or typed interaction.

Sandy must not bypass OS background-execution, microphone, or sensor
restrictions.

### 23.4 Remote command identity and idempotency

Every remote capability invocation receives a durable unique command identity
bound to the exact authorization scope. The target device deduplicates repeated
delivery of the same approved command and must not create duplicate logical
capture sessions.

The following identities must remain related but distinct:

```text
command_id
capture_session_id
device_id
microphone_id
authorization_id
correlation_id
```

Network acknowledgement is not proof that physical capture started or stopped.
No blind retry, automatic replay, or unauthorized compensation is allowed.

### 23.5 Device credentials and revocation

Device trust must support:

- cryptographic identity independent of aliases and network addresses;
- secure credential storage;
- credential rotation;
- credential expiration;
- suspension;
- revocation;
- recovery and re-pairing.

Revoked or compromised devices cannot submit new trusted requests. Offline
revocation limitations must be documented and mitigated with bounded credential
validity and local safety policies.

### 23.6 Target-device permission and consent

Sensitive remote capture requires all applicable layers:

```text
Sandy Security authorization
+ target OS permission
+ target-local consent when policy requires it
```

Remote approval cannot override target-device privacy controls. If a platform
cannot meet mandatory privacy requirements, its capability remains unavailable
on that platform.

The target device must expose local capture status and a local stop control
where the platform supports it.

### 23.7 Versioned capability negotiation

Capability advertisements are versioned profiles containing:

- supported operations;
- available sensors;
- supported activation modes;
- permission state;
- lifecycle constraints;
- resource limits;
- protocol version;
- current availability.

Advertisement is discovery only and never authorizes execution. The authority
must revalidate the actual capability state when dispatching an approved
session. Device, sensor, or permission changes cannot expand an existing
authorization.

### 23.8 Distributed artifact and data lifecycle

Remote observations and artifacts preserve:

- source device;
- source sensor;
- command and capture-session identity;
- capture, receipt, and interpretation timestamps;
- provider provenance;
- integrity metadata;
- retention state;
- deletion-verification state.

Raw sensor data remains local by default. Any authorized transfer must use an
authenticated encrypted channel and bounded retention. These are separate facts
and must not be conflated:

```text
capture completed
transfer completed
deletion verified
```

Deletion claims must identify the storage scope actually checked.

### 23.9 Concurrency, expiry, and resource controls

Sensitive sensors use deterministic concurrency policies. Exclusive ownership
is the default unless safe sharing is explicitly supported and authorized.

Session deadlines use target-local monotonic timing where applicable. Queued
requests must not begin after authorization expiry.

Resource limits must cover:

- CPU;
- memory;
- battery;
- bandwidth;
- storage;
- active sessions;
- queue length;
- artifact size.

### 23.10 Interaction continuity and response routing

Every interaction preserves:

- originating device;
- trusted session;
- response destination;
- privacy classification;
- target device, when remote.

Responses normally return to the requesting device. Cross-device response
handoff requires an authorized destination and privacy-compatible policy.

Companion devices cannot independently create durable memory, Security
decisions, or Agency authority.

### 23.11 Protocol compatibility and network behavior

The transport protocol must support:

- version negotiation;
- authenticated message exchange;
- replay rejection;
- message expiry;
- compatibility checks;
- safe rejection of security-incompatible versions.

Local operation must not depend on internet availability. Future relay services
may transport messages but may not receive Sandy Security or Agency authority.

### 23.12 Future authority migration

Authority migration remains a future capability. It requires separately
approved implementation of:

- verified durable state transfer;
- exclusive authority ownership;
- runtime-generation fencing;
- recovery reconciliation;
- prevention of concurrent active authorities;
- explicit owner acceptance.

No current implementation may imply that automatic authority migration exists.

### 23.13 Addendum acceptance boundary

Architectural completeness, deterministic tests, live platform acceptance,
owner approval, and production authorization remain separate decisions.

The current Stage F local operational acceptance remains closed and unchanged.
This plan creates no authorization for:

- live microphone, screen, camera, or location capture;
- external provider activation;
- external Agency actions;
- automatic Agency replay;
- live database replacement;
- production deployment.
