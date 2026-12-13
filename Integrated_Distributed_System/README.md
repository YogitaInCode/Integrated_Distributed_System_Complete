# Integrated Distributed System

An educational, three-node student-record service demonstrating TCP message passing, persistent Lamport clocks, replicated SQLite state, fault handling, and recovery through a Streamlit dashboard with switchable dark and light themes.

## Abstract

The project runs three independent Python node processes, each with its own SQLite database. Node 1 coordinates add, update, and delete operations. Each committed record version is sent to Nodes 2 and 3 over a validated newline-delimited JSON protocol. A durable replication outbox records pending acknowledgements; replicas apply only newer versions, and deleted records remain as tombstones so recovery cannot resurrect stale data. Persistent Lamport clocks order local and received events. The dashboard exposes node controls, records, communication events, clock progression, replica comparisons, recovery, and a guided live demonstration.

## Architecture

```mermaid
flowchart LR
    UI[Streamlit Dashboard] <-->|TCP / JSON| N1[Node 1: Primary]
    N1 <-->|REPLICATE / ACK| N2[Node 2: Replica]
    N1 <-->|REPLICATE / ACK| N3[Node 3: Replica]
    N1 --- D1[(node1.db)]
    N2 --- D2[(node2.db)]
    N3 --- D3[(node3.db)]
    N2 -. snapshot recovery .-> N1
    N3 -. snapshot recovery .-> N1
```

Each node process owns its database and logical clock. The dashboard reads nodes directly for status and monitoring; application writes are sent to primary Node 1. No database is shared between processes.

### Write and replication sequence

```mermaid
sequenceDiagram
    participant UI as Dashboard
    participant P as Node 1 (primary)
    participant R2 as Node 2
    participant R3 as Node 3
    UI->>P: CLIENT_WRITE (ADD / UPDATE / DELETE)
    P->>P: Tick clock, persist record version and outbox
    par Replicate to both peers
        P->>R2: REPLICATE(record, version, clock)
        R2->>R2: Merge newer version and persist event
        R2-->>P: ACK
    and
        P->>R3: REPLICATE(record, version, clock)
        R3->>R3: Merge newer version and persist event
        R3-->>P: ACK
    end
    P-->>UI: Primary commit and per-replica outcomes
```

## Key behavior

- **TCP protocol:** newline-delimited UTF-8 JSON, message IDs and reply correlation, action validation, bounded frame size, socket timeouts, and bounded client retries.
- **Lamport clocks:** local state-changing events increment `L`; message receives set `L := max(L, T) + 1`. Clock values are persisted in SQLite and restored without regression. Read-only monitoring requests do not tick clocks.
- **Version ordering:** each record is versioned by `(version_clock, version_node)`. A replica ignores stale versions. Delete operations retain a versioned tombstone rather than removing the row.
- **Idempotency:** write request IDs and event IDs prevent duplicate client writes and duplicate replication application.
- **Durable outbox:** primary writes and their per-replica delivery rows are committed together. Delivery attempts and failures remain visible in the dashboard. Use **Retry pending replications** after a replica returns; recovery can also merge a full state snapshot and mark versions acknowledged.
- **Recovery:** the dashboard merges record versions from available peers, including tombstones, then verifies complete state. The guided demonstration performs a real add/replicate, stops Node 2, updates while it is offline, restarts it, synchronizes it, and compares all three replicas.
- **Data preservation:** database initialization uses additive migrations. Existing `students` and `events` tables and rows are retained; do not delete the `data` directory to reset the demo.

## Database schema

| Table | Purpose |
| --- | --- |
| `students` | Latest record per student ID, including version tuple, deletion flag, and originating event ID. |
| `events` | Local, send, receive, acknowledgement, failure, and recovery events with Lamport metadata and message correlation fields. |
| `node_metadata` | Persistent node-local Lamport clock. |
| `pending_replications` | Durable primary outbox keyed by `(event_id, target_node_id)` with payload, status, attempts, and last error. |
| `write_requests` | Cached client write results keyed by message ID for request idempotency. |

Each process uses `data/node1.db`, `data/node2.db`, or `data/node3.db` by default. Set `IDS_DATA_DIR` to use a separate data directory for an isolated run.

## Run locally

Requirements: Python 3.9 or later and Windows, macOS, or Linux. SQLite is included with Python.

### Windows PowerShell

```powershell
cd Integrated_Distributed_System
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### macOS / Linux

```bash
cd Integrated_Distributed_System
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the displayed local URL (normally `http://localhost:8501`). Start nodes from the sidebar; the node cards show whether the configured TCP endpoints are responding.

## Dashboard walkthrough

1. **Student records:** add or update a student; delete from the separate clearly labeled delete form. Search each node's records and optionally show tombstones.
2. **Communication monitor:** inspect per-node message IDs, sender/receiver, event type, clocks, acknowledgements, and display-only wall time.
3. **Lamport clock visualizer:** compare live clocks and view the event timeline.
4. **Replication monitor:** compare active records, tombstones, and version tuples; inspect the primary outbox and retry failed deliveries.
5. **Fault recovery:** restart a selected replica and synchronize it from available nodes.
6. **Guided demonstration:** run the complete failure/recovery sequence. It adds a uniquely named `DEMO-*` record and intentionally leaves it in the databases; it does not clear or delete existing data.
7. **How it works:** review clock rules, write flow, and system limitations.

Node endpoints are bound to loopback by default:

| Node | Role | Address |
| --- | --- | --- |
| 1 | Primary/write coordinator | `127.0.0.1:8101` |
| 2 | Replica | `127.0.0.1:8102` |
| 3 | Replica | `127.0.0.1:8103` |

## Tests

Run the isolated unit/integration suite from the project directory:

```powershell
python -m unittest discover -s tests -v
```

The tests use temporary SQLite files and ephemeral loopback ports; they do not alter the tracked project databases. Coverage includes protocol framing and validation, persistent/concurrent clocks, passive reads, replicated writes, deduplication, stale-version rejection, offline recovery with tombstones, outbox retry, and concurrent writes.

## Project structure

```text
Integrated_Distributed_System/
├── app.py
├── requirements.txt
├── README.md
├── core/
│   ├── demo.py
│   ├── node_manager.py
│   └── protocol.py
├── nodes/
│   └── node_server.py
├── tests/
│   └── test_distributed_system.py
├── data/                 # per-node SQLite databases
└── logs/                 # node process logs
```

See [`docs/IMPLEMENTATION_REPORT.md`](docs/IMPLEMENTATION_REPORT.md) for the implementation details, validation record, and known limitations.

## Limitations

This is a local academic prototype, not a production distributed database. Node 1 is a single write coordinator; there is no consensus, quorum commit, authentication, encryption, or public-network deployment support. The outbox is durable and retries are user-triggered; it is not a background delivery service. Wall-clock timestamps are for display only. Do not expose the node sockets to an untrusted network.

## Troubleshooting

- **A node is offline:** use the sidebar start/restart control and inspect `logs/node1.log`, `logs/node2.log`, or `logs/node3.log`.
- **Port is already in use:** stop another copy of this project or change the node ports in `core/protocol.py`.
- **Streamlit is not on PATH:** run `python -m streamlit run app.py`.
- **Node missed writes:** restart it, then use **Retry pending replications** or **Synchronize selected node**.
- **PowerShell blocks venv activation:** run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the current terminal and activate again.
