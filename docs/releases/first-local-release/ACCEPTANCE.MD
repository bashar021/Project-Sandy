# Personal local release acceptance

**Decision:** `AUTHORIZED_LIMITED_LOCAL`  
**Owner:** repository owner  
**Date:** 2026-10-10  
**Target:** owner macOS host; local persistent data root only

## Scope accepted

The launch is limited to typed local Sandy: durable memory, approved local
files, Sandy-owned local calendar/reminders, drafting, and the accepted local
Security, Agency, backup, and recovery safeguards.

Native screen, microphone, location, vision, physical sensors, background
voice, remote devices, external email/calendar accounts, live external Agency
actions, and live database replacement remain disabled or unavailable. This
decision does not authorize a public release or deployment to another host.

## Executed evidence

| Check | Result |
| --- | --- |
| Personal profile smoke start | `PASS` — reported `Environment: personal-production` |
| Typed local model response | `PASS` — local Ollama `llama3:8b` responded to identity query |
| Excluded screen capture | `PASS` — request was refused by `personal-local-v1` |
| Runtime health | `PASS` — persistence, model, local calendar, Agency and monitoring available; screen/audio/location not configured |
| Clean shutdown | `PASS` |
| Read-only doctor against persistent root | `PASS` — integrity and required schema checks passed |
| Production/development database separation | `PASS` — production root is `~/Library/Application Support/Sandy/production`; the production launcher ignores inherited `SANDY_DATA_DIR` |
| Confirmed-profile persistence | `PASS` — name, profession, birthday, host role, and roommate were confirmed, saved, and recovered after a clean restart |
| Focused memory/release regression | `PASS` — 26 tests after the profile-routing correction |
| Baseline full repository regression | `PASS` — 1104 passed, 8 deferred/skipped before the final focused profile-routing correction; a subsequent complete suite remains required for a new release fingerprint |

The skipped tests require separately authorized live provider/model acceptance
and remain deferred. This decision does not turn them into passing tests.

## Use

Start Sandy with:

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
MODEL_NAME=llama3:8b ./scripts/launch_personal_sandy.sh
```

For operational detail, see [launch instructions](LAUNCH.md). The exact
profile is implemented by `SANDY_RELEASE_PROFILE=personal-local-v1`; it cannot
enable deferred native or external capability classes through ordinary CLI
requests.
