from __future__ import annotations

import time

import streamlit as st

from core.protocol import request

from core.node_manager import start_all, start_node, stop_node



st.set_page_config(page_title="Distributed Systems Lab",
                   layout="wide", initial_sidebar_state="expanded")



# ---- visual theme ----

st.markdown("""

<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Manrope', sans-serif; }

:root {
    color-scheme: light;
    --primary-color: #315eb5;
    --background-color: #f3f6fa;
    --secondary-background-color: #ffffff;
    --text-color: #172033;
    --font: 'Manrope', sans-serif;
}

[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stMainBlockContainer"] {
    background: #f3f6fa;
    color: #172033;
}
[data-testid="stHeader"] { background: rgba(243, 246, 250, 0.96); }
[data-testid="stMainBlockContainer"] {
    max-width: 1600px;
    padding: 1.5rem clamp(1.25rem, 3vw, 3rem) 2rem;
}
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"],
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] {
    color: #25324a;
}
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4 { letter-spacing: -0.02em; }
[data-testid="stSidebar"] {
    background: #111c2e;
    border-right: 1px solid #27344b;
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 1.4rem 1.1rem; }
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] { color: #e5edf8; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #aab8ca; }
[data-testid="stSidebar"] hr { border-color: #29364d; }
[data-testid="stSidebar"] .stButton > button {
    min-height: 2.65rem;
    background: #1c2a40;
    border: 1px solid #334259;
    color: #eef4fb;
    transition: background 150ms ease, border-color 150ms ease;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: #315eb5;
    border-color: #315eb5;
    color: #ffffff;
}
[data-testid="stSidebar"] .stButton > button p { color: #eef4fb !important; }
[data-testid="stSidebar"] .stButton > button[kind="primary"] p { color: #ffffff !important; }
[data-testid="stSidebar"] .stButton > button:hover { background: #293b56; border-color: #58739b; }
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover { background: #254c9a; }
[data-testid="stSidebar"] code {
    background: #0d1524;
    border: 1px solid #29364d;
    color: #c3d5f3;
}

.hero {
    position: relative;
    overflow: hidden;
    padding: clamp(22px, 3vw, 34px);
    border: 1px solid #d9e2ed;
    border-radius: 16px;
    background: linear-gradient(115deg, #ffffff 0%, #ffffff 66%, #edf3fc 100%);
    box-shadow: 0 6px 24px rgba(33, 48, 74, 0.06);
    margin-bottom: 20px;
}
.hero::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 4px;
    background: #315eb5;
}
.hero h1 { color: #172033 !important; font-size: clamp(1.65rem, 3vw, 2.15rem); margin: 0 0 7px; font-weight: 800; letter-spacing: -0.03em; }
.hero p { color: #58677d !important; margin: 0; font-size: 0.98rem; line-height: 1.6; }
.eyebrow { display: none; }

.metric {
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 16px 18px;
    min-height: 108px;
    height: 100%;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.045);
}
.metric .label { color: #64738a; font-size: 0.73rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.07em; line-height: 1.4; }
.metric .value { color: #1c355e; font-size: clamp(1.35rem, 2vw, 1.75rem); font-weight: 800; margin: 6px 0 2px; line-height: 1.2; overflow-wrap: anywhere; }

.node-card {
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 18px;
    min-height: 156px;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.045);
}
.node-card b { color: #172033; }
.node-card h2 { color: #172033 !important; }
.online { color: #18866d; font-weight: 800; }
.offline { color: #c64b55; font-weight: 800; }
.small-muted { color: #65748a; font-size: 0.82rem; }

div[data-testid="stTabs"] {
    background: #ffffff;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    padding: 4px 12px 0;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.04);
    margin: 1.3rem 0 1rem;
}
div[data-testid="stTabs"] button,
div[data-testid="stTabs"] [data-baseweb="tab"],
div[data-testid="stTabs"] [data-baseweb="tab"] p { color: #526178 !important; font-weight: 700; }
div[data-testid="stTabs"] button[aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"],
div[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] p { color: #244b91 !important; }
div[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background: #315eb5 !important; }

.stButton > button {
    min-height: 2.6rem;
    border-radius: 9px;
    border: 1px solid #cbd5e2;
    background: #ffffff;
    color: #25324a !important;
    font-weight: 700;
    transition: background 150ms ease, border-color 150ms ease, box-shadow 150ms ease;
}
.stButton > button[kind="primary"] {
    background: #315eb5;
    border: 1px solid #315eb5;
    color: #ffffff !important;
    font-weight: 800;
}
.stButton > button p { color: #25324a !important; }
.stButton > button[kind="primary"] p { color: #ffffff !important; }
.stButton > button:not(:disabled):hover { background: #f0f4fa; border-color: #9bacc4; }
.stButton > button[kind="primary"]:not(:disabled):hover { background: #254c9a; border-color: #254c9a; }

[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"],
[data-testid="stAppViewContainer"] [data-testid="stWidgetLabel"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] p {
    color: #34445c !important;
}
[data-testid="stAppViewContainer"] input,
[data-testid="stAppViewContainer"] textarea,
[data-testid="stAppViewContainer"] [role="combobox"],
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div,
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div,
[data-testid="stAppViewContainer"] [data-baseweb="input"] > div {
    background: #ffffff !important;
    color: #172033 !important;
    border-color: #cbd5e2 !important;
}
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"] {
    background: #f5f7fb !important;
    color: #526178 !important;
    border: 1px solid #cbd5e2 !important;
}
[data-testid="stAppViewContainer"] [role="group"] button[aria-haspopup="listbox"] svg { fill: #526178; }
[data-testid="stAppViewContainer"] [data-baseweb="select"] > div > div:last-child {
    background: #f5f7fb !important;
    border-left: 1px solid #d5deea !important;
}
[data-testid="stAppViewContainer"] input::placeholder,
[data-testid="stAppViewContainer"] textarea::placeholder {
    color: #78869a !important;
    opacity: 1;
}
[data-testid="stAppViewContainer"] [data-baseweb="select"] svg { fill: #526178; }
[data-testid="stAppViewContainer"] [role="listbox"],
[data-testid="stAppViewContainer"] [role="option"] {
    background: #ffffff;
    color: #25324a;
}
[data-testid="stAppViewContainer"] [role="option"]:hover { background: #edf3fc; }
[role="listbox"],
[role="option"] { background: #ffffff !important; color: #25324a !important; }
[role="option"]:hover,
[role="option"][data-focused="true"] { background: #edf3fc !important; }
[data-testid="stAppViewContainer"] [data-testid="stDataFrame"] {
    border: 1px solid #d7e0eb;
    border-radius: 11px;
    overflow: hidden;
}
[data-testid="stAppViewContainer"] [data-testid="stAlert"] { border-radius: 10px; }
[data-testid="stAppViewContainer"] [data-testid="stAlert"] p { color: #26364d !important; }
[data-testid="stAppViewContainer"] [data-testid="stCaptionContainer"] { color: #65748a; }
[data-testid="stAppViewContainer"] [data-testid="stTab"] {
    color: #526178 !important;
    border-radius: 9px 9px 0 0;
}
[data-testid="stAppViewContainer"] [data-testid="stTab"] p { color: #526178 !important; }
[data-testid="stAppViewContainer"] [data-testid="stTab"][aria-selected="true"],
[data-testid="stAppViewContainer"] [data-testid="stTab"][aria-selected="true"] p {
    color: #244b91 !important;
}
[data-testid="stAppViewContainer"] [data-testid="stTab"]:hover { background: #f3f6fb; }
[data-testid="stAppViewContainer"] .react-aria-SelectionIndicator { background: #315eb5 !important; }

div[data-testid="stForm"] {
    background: #ffffff;
    padding: 18px;
    border: 1px solid #dde5ef;
    border-radius: 13px;
    box-shadow: 0 4px 14px rgba(33, 48, 74, 0.04);
}
div[data-testid="stForm"] [data-testid="stFormSubmitButton"] { width: 100%; }
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"],
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] {
    width: 100%;
    min-height: 2.8rem;
    border-radius: 9px;
    font-weight: 800;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"] {
    background: #315eb5 !important;
    border: 1px solid #315eb5 !important;
    color: #ffffff !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"] p {
    color: #ffffff !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] {
    background: #ffffff !important;
    border: 1px solid #b54754 !important;
    color: #a43542 !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"] p {
    color: #a43542 !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: #254c9a !important;
}
div[data-testid="stForm"] [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
    background: #fff1f2 !important;
    border-color: #9c3440 !important;
}
div[data-testid="stForm"] [data-testid="stFormSubmitButton"] button:focus-visible {
    outline: 3px solid #8aadeb;
    outline-offset: 2px;
}
code, pre { font-family: 'DM Mono', monospace; }

@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] { padding: 1rem 1rem 1.5rem; }
    .hero { padding: 22px 20px 22px 24px; }
    .node-card { min-height: 0; }
    div[data-testid="stTabs"] { padding-left: 4px; padding-right: 4px; }
    div[data-testid="stTabs"] [role="tablist"] { flex-wrap: wrap; }
    div[data-testid="stTabs"] [data-testid="stTab"] { padding: 0.55rem 0.5rem; }
}

</style>

""", unsafe_allow_html=True)



if "last_result" not in st.session_state:

    st.session_state.last_result = None

if "notice" not in st.session_state:

    st.session_state.notice = ""



def safe_request(node_id, payload, timeout=2.0):

    try:

        return request(node_id, payload, timeout=timeout)

    except Exception as exc:

        return {"ok": False, "error": str(exc)}



def get_status(node_id):

    result = safe_request(node_id, {"action": "PING"})

    return result if result.get("ok") else {"ok": False, "node_id": node_id,

                                             "clock": "—", "records": "—",

                                             "error": result.get("error", "Offline")}



def metric(label, value, note=""):

    st.markdown(f'<div class="metric"><div class="label">{label}</div><div class="value">{value}</div><div class="small-muted">{note}</div></div>', unsafe_allow_html=True)



# Sidebar controls

with st.sidebar:

    st.markdown("## Control Center")

    st.caption("LOCAL DISTRIBUTED CLUSTER")

    if st.button("Start all nodes", use_container_width=True, type="primary"):

        results = start_all()

        st.session_state.notice = " | ".join(message for _, message in results)

        st.rerun()

        # Node controls
    node_rows = [
        (1, "N1"),
        (2, "N2"),
        (3, "N3")
    ]

    for node_id, node_name in node_rows:
        start_col, stop_col = st.columns(2)

        with start_col:
            if st.button(
                f"Start {node_name}",
                use_container_width=True,
                key=f"start_node_{node_id}"
            ):
                result = start_node(node_id)
                st.session_state.notice = result[1]
                st.rerun()

        with stop_col:
            if st.button(
                f"Stop {node_name}",
                use_container_width=True,
                key=f"stop_node_{node_id}"
            ):
                result = stop_node(node_id)
                st.session_state.notice = result[1]
                st.rerun()

    st.divider()

    st.markdown("**Network configuration**")

    st.code("N1  127.0.0.1:8101\nN2  127.0.0.1:8102\nN3  127.0.0.1:8103", language="text")

    st.caption("Node 1 coordinates writes. Nodes 2 and 3 maintain replicas.")

    if st.button("Refresh dashboard", use_container_width=True):

        st.rerun()



statuses = {i: get_status(i) for i in (1, 2, 3)}

online_count = sum(1 for s in statuses.values() if s.get("ok"))



st.markdown("""

<div class="hero">

  <h1>Integrated Distributed System</h1>

  <p>Live communication · Lamport logical clocks · replicated student records · fault recovery</p>

</div>

""", unsafe_allow_html=True)



if st.session_state.notice:

    st.info(st.session_state.notice)

    st.session_state.notice = ""



# Overview metrics

m1, m2, m3, m4 = st.columns(4)

with m1: metric("Cluster health", f"{online_count}/3", "nodes online")

with m2: metric("Primary node", "NODE 1", "write coordinator")

with m3: metric("Replication", "ACTIVE" if online_count > 1 else "WAITING", "peer updates on each write")

with m4:

    max_clock = max([s["clock"] for s in statuses.values() if s.get("ok")], default=0)

    metric("Highest observed clock", max_clock, "Lamport logical time")



st.markdown("### Node cluster")

node_cols = st.columns(3)

for idx, node_id in enumerate((1, 2, 3)):

    status = statuses[node_id]

    with node_cols[idx]:

        state_class = "online" if status.get("ok") else "offline"

        state_text = "ONLINE" if status.get("ok") else "OFFLINE"

        st.markdown(

            f'<div class="node-card"><div style="display:flex;justify-content:space-between">'

            f'<b>NODE {node_id}</b><span class="{state_class}">{state_text}</span></div>'

            f'<h2 style="margin:14px 0 2px;color:#f4f7ff">{status.get("clock","—")}</h2>'

            f'<div class="small-muted">Lamport clock</div>'

            f'<div style="margin-top:12px;color:#526178">Records: <b>{status.get("records","—")}</b></div>'

            f'<div class="small-muted">127.0.0.1:{8100+node_id}</div></div>',

            unsafe_allow_html=True

        )

        if not status.get("ok"):

            st.caption("Start this node from the sidebar.")



tabs = st.tabs(["Student records", "Lamport clocks & events", "Replication & recovery", "How it works"])



with tabs[0]:

    left, right = st.columns([1, 1.35], gap="large")

    with left:

        st.markdown("#### Create / update a record")

        with st.form("student_write_form", clear_on_submit=True):

            student_id = st.text_input("Student ID", placeholder="e.g. 101")

            name = st.text_input("Student name", placeholder="e.g. Asha Kumar")

            department = st.selectbox("Department", ["AIML", "CSE", "ISE", "ECE", "EEE", "Mechanical", "Civil", "Other"])

            submitted = st.form_submit_button("Save and replicate", type="primary", use_container_width=True)

        if submitted:

            if not student_id.strip() or not name.strip():

                st.error("Please enter both Student ID and student name.")

            elif not statuses[1].get("ok"):

                st.error("Primary Node 1 is offline. Start Node 1 before writing.")

            else:

                result = safe_request(1, {"action": "CLIENT_WRITE", "operation": "ADD",

                                          "student_id": student_id.strip(), "name": name.strip(),

                                          "department": department}, timeout=8)

                st.session_state.last_result = result

                if result.get("ok"):

                    st.success(f"Write committed at Node 1 with Lamport timestamp {result['clock']}.")

                else:

                    st.error(result.get("error", "Write failed."))

                st.rerun()



        st.markdown("#### Delete a record")

        with st.form("delete_form"):

            delete_id = st.text_input("Student ID to delete")

            delete_submitted = st.form_submit_button(
                "Delete and replicate",
                type="secondary",
                use_container_width=True
            )

        if delete_submitted:

            if not delete_id.strip():

                st.warning("Enter a Student ID.")

            else:

                result = safe_request(1, {"action": "CLIENT_WRITE", "operation": "DELETE",

                                          "student_id": delete_id.strip()}, timeout=8)

                st.session_state.last_result = result

                if result.get("ok"):

                    st.success(f"Delete event timestamp: {result['clock']}")

                else:

                    st.error(result.get("error", "Delete failed."))

                st.rerun()



    with right:

        st.markdown("#### Replication result")

        result = st.session_state.last_result

        if result and result.get("ok"):

            st.markdown(f"**Event:** `{result.get('event_id','')[:12]}…`")

            st.markdown(f"**Primary Lamport timestamp:** `{result.get('clock')}`")

            for replica in result.get("replicas", []):

                if replica.get("ok"):

                    st.success(f"Node {replica['node_id']}: {replica.get('message','Replicated')}")

                else:

                    st.error(f"Node {replica['node_id']}: replication pending — {replica.get('message','offline')}")

        elif result:

            st.error(result.get("error", "Last operation failed."))

        else:

            st.info("Submit a record to see its replication acknowledgements here.")



        st.markdown("#### Current records by node")

        selected_node = st.selectbox("View replica", [1, 2, 3], format_func=lambda n: f"Node {n}")

        state = safe_request(selected_node, {"action": "GET_STATE"})

        if state.get("ok"):

            visible = [r for r in state["records"] if not r.get("deleted")]

            if visible:

                import pandas as pd

                st.dataframe(pd.DataFrame([{

                    "Student ID": r["student_id"], "Name": r["name"],

                    "Department": r["department"], "Version clock": r["version_clock"],

                    "Origin node": r["version_node"]

                } for r in visible]), use_container_width=True, hide_index=True)

            else:

                st.info("No active records in this replica.")

        else:

            st.warning(f"Node {selected_node} is unavailable.")



with tabs[1]:

    st.markdown("#### Logical clock comparison")

    clock_rows = []

    for n, s in statuses.items():

        clock_rows.append({"Node": f"Node {n}", "Status": "ONLINE" if s.get("ok") else "OFFLINE",

                           "Lamport clock": s.get("clock", "—"), "Active records": s.get("records", "—")})

    st.dataframe(clock_rows, use_container_width=True, hide_index=True)

    st.caption("A message receive event updates the receiver clock using max(local clock, sender timestamp) + 1.")

    event_node = st.selectbox("Show event log for", [1, 2, 3], key="event_node")

    events_result = safe_request(event_node, {"action": "GET_EVENTS", "limit": 80})

    if events_result.get("ok") and events_result.get("events"):

        import pandas as pd

        event_data = [{

            "Event": e["event_type"], "Description": e["description"],

            "Lamport time": e["lamport_clock"], "Wall time (display only)": e["created_at"]

        } for e in events_result["events"]]

        st.dataframe(pd.DataFrame(event_data), use_container_width=True, hide_index=True)

    elif not events_result.get("ok"):

        st.warning(f"Node {event_node} is offline.")

    else:

        st.info("No events recorded yet. Start the nodes and perform an operation.")



with tabs[2]:

    st.markdown("#### Replica recovery")

    st.write("If a node was offline while writes occurred, restart it and synchronize it from the available replicas.")

    recovery_node = st.selectbox("Node to recover", [2, 3], key="recovery_node")

    if st.button("Synchronize selected node", type="primary"):

        target_status = get_status(recovery_node)

        if not target_status.get("ok"):

            st.error(f"Node {recovery_node} is offline. Start it first from the sidebar.")

        else:

            source_ids = [i for i in (1, 2, 3) if i != recovery_node and get_status(i).get("ok")]

            if not source_ids:

                st.error("No online source replica is available.")

            else:

                # Merge records from each available source. Version tuple resolves stale copies.

                synced = 0

                errors = []

                for source_id in source_ids:

                    source_state = safe_request(source_id, {"action": "GET_STATE"})

                    if not source_state.get("ok"):

                        errors.append(f"Could not read Node {source_id}.")

                        continue

                    for record in source_state.get("records", []):

                        applied = safe_request(recovery_node, {

                            "action": "SYNC_APPLY", "record": record,

                            "sender_clock": source_state.get("clock", 0)

                        })

                        if applied.get("ok") and applied.get("changed"):

                            synced += 1

                        elif not applied.get("ok"):

                            errors.append(applied.get("error", "sync failed"))

                if errors:

                    st.warning("Recovery completed with warnings: " + "; ".join(errors[:3]))

                else:

                    st.success(f"Recovery complete. {synced} record version(s) applied to Node {recovery_node}.")

                st.rerun()



    st.markdown("#### Failure simulation")

    st.write("Use the sidebar to stop Node 2, perform a write, restart Node 2, and recover it here.")

    st.warning("This demo uses a primary-write design. If Node 1 is offline, new writes are unavailable; existing replicas remain readable.")



with tabs[3]:

    st.markdown("#### Architecture")

    st.code("""

          Streamlit Dashboard

                  |

             TCP / JSON

                  |

             Node 1 (Primary)

              /          \

         TCP replication  TCP replication

            /                \

       Node 2               Node 3

       Replica              Replica

       SQLite               SQLite

    """, language="text")

    st.markdown("#### Lamport logical clock rules")

    st.latex(r"L := L + 1")

    st.write("For every local event, the node increments its own logical clock.")

    st.latex(r"L := \max(L, T) + 1")

    st.write("When a node receives a message carrying timestamp T, it sets its clock to the maximum of its current value and T, then increments it.")

    st.markdown("#### Replication flow")

    st.markdown("""

    1. Dashboard sends a write request to primary Node 1.

    2. Node 1 increments its clock, stores the version in its local SQLite database and creates an event ID.

    3. Node 1 sends the record and its Lamport timestamp to Nodes 2 and 3.

    4. Each receiving replica updates its clock using the receive rule, applies the newest record version and sends an acknowledgement.

    5. If a replica was offline, the recovery tab merges record versions from available nodes.

    """)

    st.markdown("#### Important limitations")

    st.info("This is an academic prototype. It demonstrates message passing, logical clocks, replication and recovery; it does not implement consensus, quorum commits, secure authentication or production-grade conflict resolution.")



st.markdown("<div style='text-align:center;color:#7c899a;padding:24px 0 8px;font-size:.8rem'>DISTRIBUTED SYSTEMS LAB · PYTHON · TCP SOCKETS · SQLITE · STREAMLIT</div>", unsafe_allow_html=True)
