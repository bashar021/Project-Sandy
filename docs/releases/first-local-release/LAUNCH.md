# Personal local launch

This procedure launches only the approved first-release scope: typed local
interaction, durable memory, local files in approved scope, Sandy-owned local
calendar/reminders, drafting, and the local Security/Agency safeguards.

It explicitly disables native sensor capture, remote device control, external
integrations, and background voice through `personal-local-v1`.

## Before first use

1. Confirm a local Ollama model is available. The launcher defaults to
   `llama3:8b`; set `MODEL_NAME` if you use another installed local model.
2. Review the persistent data location. The default is
   `~/Library/Application Support/Sandy/production`. It contains your Sandy SQLite data
   and must be protected by your macOS account backup/encryption policy.
3. Run the read-only doctor after the first clean shutdown, using the same
   environment values.

## Start

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
MODEL_NAME=llama3:8b ./scripts/launch_personal_sandy.sh
```

## Database separation

The two launchers use different roots by default:

| Purpose | Command | Default data root |
| --- | --- | --- |
| Private local release | `./scripts/launch_personal_sandy.sh` | `~/Library/Application Support/Sandy/production` |
| Development | `./scripts/launch_development_sandy.sh` | `<repository>/data/development` |

The personal launcher deliberately ignores an inherited `SANDY_DATA_DIR`, so a
temporary acceptance root can never accidentally become the production
database. To move the private release root deliberately, set
`SANDY_PERSONAL_DATA_DIR` to a non-temporary, non-development directory.

The launcher creates the data directory with a restrictive umask and sets:

```text
SANDY_RELEASE_PROFILE=personal-local-v1
NATIVE_SENSOR_CAPTURE=disabled
REMOTE_DEVICE_CONTROL=disabled
EXTERNAL_INTEGRATIONS=disabled
BACKGROUND_VOICE=disabled
```

The CLI must report `Environment: personal-production`. A screen-capture
request must report that capture is intentionally disabled.

## Verify after initial launch

Exit Sandy cleanly, then run:

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy
SANDY_RELEASE_PROFILE=personal-local-v1 \
SANDY_DATA_DIR="$HOME/Library/Application Support/Sandy/production" \
MODEL_PROVIDER=ollama MODEL_NAME=llama3:8b \
./.venv/bin/python scripts/sandy_doctor.py
```

Expected: required checks are `PASS`; sensor provider lines can remain
`EXTERNALLY_DEFERRED` because those capabilities are excluded.

## Operational limits

This is a personal local deployment, not permission for external emails,
external calendars, remote-device control, voice activation, sensor capture,
or live database replacement. Backups remain verification-to-alternate only.
See [scope](SCOPE.MD), [deferred work](../../roadmap/DEFERRED_WORK.md), and
[Gate 5 acceptance](../../operations/stage-f/gate-5/GATE_5_ACCEPTANCE.MD).
