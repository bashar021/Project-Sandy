# Sandy Local Calendar — Implementation Record

## Decision

Sandy now owns a provider-neutral local calendar backed by its existing SQLite
state database. The calendar is independent of Apple Calendar, Google Calendar,
Microsoft Calendar, and imported ICS files. External providers remain optional
read-only sources until a separately approved Phase 6 security and Agency
integration is completed.

## Implemented in this slice

### Domain contracts

`CalendarAccount` and `CalendarEvent` remain the shared calendar models used by
the temporal context adapter. Events now also carry optional description,
timezone, all-day, status, participants, recurrence metadata, reminder rules,
source, provenance, and optimistic version information. Existing ICS callers
remain compatible.

### Persistence

`CalendarService.initialize()` creates the Sandy-owned tables:

- `sandy_calendars`
- `sandy_calendar_events`

The schema uses foreign keys, UTC timestamp storage, JSON fields for extensible
metadata, and idempotent table creation. Event deletion is represented as a
cancelled version rather than physical removal, preserving a truthful history
for later audit and conflict handling.

### Categories and scopes

Kernel construction registers these default local scopes:

- `personal` — category `personal`
- `work` — category `work`

Additional categories can be registered without changing the provider or
temporal contracts. Categories are query filters, not authorization grants.

### Read/query behavior

The local provider supports timezone-qualified interval-overlap queries and
excludes cancelled events. Results are ordered deterministically by start time
and event ID. The existing `TemporalContextAdapter` consumes the same
`CalendarService`, so local events use the existing upcoming/active/ended,
freshness, and provenance path.

### Mutation safety at the storage boundary

Create, update, and cancel primitives are available only for the
`sandy-local` provider. Invalid time ranges and unsupported statuses are
rejected. Updates and cancellation require the caller's expected version, so a
stale caller cannot overwrite a newer event.

These primitives are not user authorization. Public natural-language calendar
mutations must be connected to Sandy's existing Agency approval lifecycle in a
later slice before they are exposed as an action capability.

## Tests added or run

Focused local-calendar tests cover:

- persistence and category-filtered retrieval;
- optimistic update conflict detection;
- soft cancellation and exclusion from queries;
- invalid event ranges;
- external ICS remaining read-only;
- no assumption of Apple Calendar.

Command:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_sandy_local_calendar.py \
  tests/unit/test_phase4_calendar.py \
  tests/unit/test_phase4_temporal.py
```

## User-facing integration completed

The CLI now recognizes deterministic local-calendar requests before model
processing:

- `show my calendar`, `what is on my calendar today`, and `tomorrow` queries;
- `add/create/schedule ... event` proposals;
- `move/reschedule/update ...` proposals;
- `cancel/delete ... event` proposals;
- explicit `yes`/`no` confirmation for the exact pending mutation;
- `show/list due reminders` queries.

Reminder handling supports a default 15-minute reminder when an event is
created with `remind me`, additional offsets such as `30 minutes before`,
hours/days before, explicit reminder times, and removal of reminders. Each
change is proposed and requires confirmation.

Calendar mutations are registered through the existing Agency capability
registry as `calendar.sandy.local.mutate`. The capability is medium risk and
requires approval. The action parameters are frozen before confirmation,
approved by the existing Security/Agency path, and executed by the registered
local-calendar executor. No direct conversational path writes SQLite.

Reminder rules are stored with events and evaluated deterministically by the
calendar service. The current notification policy is explicit in-app
presentation when the user asks for due reminders; it does not start a
background notifier, send messages, or create autonomous external actions.
This keeps the capability truthful and bounded while an OS notification
provider remains a separate integration decision.

Event output intentionally omits descriptions, participants, and provenance
details from ordinary calendar summaries. Detailed fields remain available to
trusted internal services and can be exposed later through a separate privacy
policy.

## Remaining bounded work

The local calendar capability is integrated and acceptance-tested. These are
future extensions, not missing basic chat integration:

1. OS-level/background reminder notifications and snooze behavior.
2. Recurrence expansion beyond storing a recurrence rule.
3. Rich conflict-resolution UI beyond optimistic version checks.
4. Calendar backup/restore-specific evidence beyond the shared database
   backup/restore tests.
5. Optional external-provider imports and account integrations.

No live external calendar access, email capability, or autonomous action was
added by this implementation.
