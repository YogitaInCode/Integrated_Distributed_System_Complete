# Implementation Report

## Project abstract

This project demonstrates a small distributed student-record service composed of three independent Python TCP servers. Node 1 coordinates writes, while Nodes 2 and 3 maintain their own SQLite replicas. The Streamlit dashboard presents node health, record CRUD, communication metadata, Lamport-clock progression, replication state, node lifecycle controls, fault recovery, and a guided live demonstration.

The implementation focuses on observable distributed-systems behavior: messages are framed and correlated, logical clocks persist across process restarts, record versions have deterministic ordering, retries are idempotent, failed deliveries remain in a durable outbox, and deleted rows are retained as tombstones during synchronization.

## Objectives

- Keep each replica process and database independent.
- Use a bounded, validated TCP/JSON request-response protocol.
- Persist monotonic Lamport clocks and useful message/event metadata.
- Support add, update, and delete operations through primary Node 1.
- Replicate concurrently to both peer nodes and expose acknowledgements and failures.
- Recover offline replicas without deleting existing records or resurrecting stale versions.
- Provide a professional, consistent dark dashboard with clearly labeled controls and visible information.
- Document architecture, schema, algorithms, test commands, and limitations.

## Architecture and message flow

The dashboard speaks directly to Node 1 for writes and to each node for read-only monitoring. Node 1 stores a local version and an outbox entry for each replica before attempting network delivery. Each peer validates and applies a record only when its `(version_clock, version_node)` tuple is newer than its current tuple. A receiver acknowledges the request; Node 1 updates the outbox status.

During recovery, the dashboard reads state snapshots from online nodes and sends records to the recovering node. The same version comparison applies to both live replication and synchronization. A deleted student is transmitted as a tombstone (`deleted = 1`), not omitted from the snapshot.

### Lamport clock rules

For a local state-changing event:

```text
L := L + 1
```

For a received message carrying sender clock `T`:

```text
L := max(L, T) + 1
```

Clock values are saved in `node_metadata` and initialized using the greatest known clock among metadata, historical events, and record versions. Dashboard status and state reads do not advance clocks. Wall-clock timestamps are informational only.

### Record ordering and idempotency

A record's version is `(version_clock, version_node)`. Python tuple ordering provides a deterministic tie-break when clocks match. Each client write has a message ID; each logical record change has an event ID. The `write_requests` cache makes duplicate client requests idempotent, and event IDs prevent duplicate replication application. A stale version is acknowledged without replacing newer local data.

## TCP protocol

- UTF-8 JSON with one message per newline-terminated frame.
- Maximum frame size: 1 MiB.
- Supported actions are explicitly allow-listed and include `PING`, `GET_STATE`, `GET_EVENTS`, `CLIENT_WRITE`, `REPLICATE`, `SYNC_APPLY`, `GET_REPLICATION_STATUS`, `RETRY_PENDING`, `MARK_SYNCED`, and `SHUTDOWN`.
- Responses correlate to the request's `message_id` with `reply_to`; the client validates the responding node identity.
- Requests use finite socket timeouts and bounded retries. The primary retries peer delivery with a stable message ID and persists the attempt/result in SQLite.
- Errors are returned with a structured `ok: false` response or surfaced to the caller; the dashboard displays network and write errors rather than treating them as successful results.

## Database design and migration

Each node has a separate SQLite file. The primary schema contains:

| Table | Responsibility |
| --- | --- |
| `students` | Latest student version, including tombstone flag and source event. |
| `events` | Local operations, sends, receives, acknowledgements, failures, and synchronization events. |
| `node_metadata` | Persistent logical clock. |
| `pending_replications` | Per-event/per-target outbox state, payload, retry count, and last error. |
| `write_requests` | Cached response for idempotent client write requests. |

Initialization creates missing tables and adds only missing columns. The pre-existing `students` and `events` tables and rows are retained. Before exercising the migration against the project databases, copies of the three databases were migrated in a temporary directory; each copy retained its original 10 student rows. The live project database files were not reset by this migration check.

## Dashboard functionality

- **Overview:** total/online/offline nodes, primary health, active-record count, highest observed clock, replication status, pending work, node cards, and architecture diagram.
- **Student records:** add/update form, separate delete form, per-node listing, text search, and optional tombstone display.
- **Communication monitor:** per-node message IDs, sender/receiver, event type, clocks, acknowledgements, and display-only wall time with filters.
- **Lamport visualizer:** current clock table and an event-ordered line chart derived from stored events.
- **Replication monitor:** complete record/version/tombstone comparison, node summary, outbox details, and bounded retry control.
- **Fault recovery:** restart a replica and synchronize state from the available peers.
- **Guided demonstration:** start nodes, add and replicate a unique demo record, stop Node 2, update while it is offline, restart/synchronize it, then verify all three full record maps. The demo leaves its unique `DEMO-*` record in the selected database and never clears existing data.
- **Lifecycle controls:** start, stop, and restart nodes individually or as a cluster.

## Test and validation record

Run the isolated tests from the project directory:

```powershell
python -m unittest discover -s tests -v
```

The current test suite contains nine passing tests covering:

1. newline JSON framing, correlation, and unsupported actions;
2. persistent Lamport clocks and non-regression after restart;
3. serialized clock increments under concurrent local events;
4. primary write replication and passive monitoring reads;
5. idempotent duplicate client writes;
6. duplicate replication and stale-version rejection;
7. offline replica recovery with deletion tombstones and outbox acknowledgement;
8. retrying durable outbox entries after a replica returns; and
9. concurrent primary writes converging on all replicas.

The test fixtures use temporary SQLite files and ephemeral loopback ports; they do not modify the tracked project databases. Pylance workspace diagnostics returned no items, and syntax validation passed for the dashboard, protocol, node manager, demo helper, and node server.

The dashboard was also exercised end-to-end using isolated SQLite copies created from the project databases. All three nodes started and reported online with the original active records visible; the guided failure/recovery demo completed and verified convergence. The dashboard Add, Update, and Delete flow was then exercised on a separate test record: all replicas received the tombstone at the same version. The original project database files were not written during these checks.

## Known limitations

- Node 1 is a single write coordinator; no consensus, quorum write, or automatic primary failover is provided.
- Outbox retries are user-triggered (bounded batches), not a background delivery worker.
- There is no authentication or encryption. Node endpoints bind to loopback by default and should not be exposed to untrusted networks.
- The project is an educational prototype and is not intended for production workloads.
- The guided demo writes one additional uniquely named record and keeps it so the operation is auditable.
