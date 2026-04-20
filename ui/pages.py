from __future__ import annotations

import json

import streamlit as st

from ..models import User
from ..services.bootstrap import ServiceContainer
from .components import (
    inject_css,
    render_hero,
    render_kpi,
    render_panel,
    render_principle_card,
    render_session_card,
    render_source_card,
    render_transcript,
)

AUTH_KEY = "vcare_current_user_id"


def _logout() -> None:
    if AUTH_KEY in st.session_state:
        del st.session_state[AUTH_KEY]
    st.rerun()


def _current_user(container: ServiceContainer) -> User | None:
    user_id = st.session_state.get(AUTH_KEY)
    return container.auth.get_user(user_id)


def _lookup_sources(container: ServiceContainer):
    documents = {document.id: document for document in container.repository.list_source_documents()}
    chunks = {chunk.id: chunk for chunk in container.repository.list_source_chunks()}
    return documents, chunks


def _render_login(container: ServiceContainer) -> None:
    render_hero(
        "VCARE-SG",
        "A Singapore-grounded clinical reasoning workspace that asks the learner to think first, then uses bounded AI to interrogate the reasoning rather than replace it.",
    )
    st.markdown(f"<div class='vcare-banner'>{container.config.login_banner}</div>", unsafe_allow_html=True)
    col_main, col_side = st.columns([1.6, 1])
    with col_main:
        render_panel(
            "Why this feels different",
            (
                "<p>The platform is designed around value-conscious reasoning, not answer delivery. "
                "Every session begins with your own account of the problem, then layers in Socratic pressure, curated evidence, and AVBC anchors.</p>"
            ),
        )
        cols = st.columns(3)
        with cols[0]:
            render_kpi("Mode", "Think-first")
        with cols[1]:
            render_kpi("Corpus", "Curated AVBC")
        with cols[2]:
            render_kpi("Study design", "Control vs scaffolded")
    with col_side:
        render_panel(
            "Invite-only access",
            "<p>In memory mode, all seeded demo accounts use the password <code>demo-pass-2026</code>.</p>",
        )
        with st.form("login-form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Enter the pilot")
    if submitted:
        user = container.auth.authenticate(email, password)
        if user is None:
            st.error("Login failed.")
        else:
            st.session_state[AUTH_KEY] = user.id
            st.rerun()


def _render_trainee(container: ServiceContainer, user: User) -> None:
    participant = container.sessions.get_participant_for_user(user.id)
    documents, chunks = _lookup_sources(container)
    if participant is None:
        st.error("No participant record exists for this trainee.")
        return

    render_hero(
        "VCARE-SG Learning Workspace",
        "Work through one pilot case twice, once with bounded scaffolding and once without it. The point is not what the AI says first. The point is what your reasoning can stand up to.",
    )
    tab_dashboard, tab_followup = st.tabs(["Dashboard", "Follow-up"])

    with tab_dashboard:
        sessions = container.sessions.list_participant_sessions(participant.id)
        if not sessions:
            st.info("No sessions are assigned.")
            return
        overview_cols = st.columns(4)
        with overview_cols[0]:
            render_kpi("Consent", participant.consent_status.title())
        with overview_cols[1]:
            render_kpi("Release", "Open" if participant.released else "Held")
        with overview_cols[2]:
            render_kpi("Counterbalance", participant.counterbalance_group)
        with overview_cols[3]:
            render_kpi("Completed", str(len([item for item in sessions if item.status == 'complete'])))
        st.markdown("#### Study sessions")
        card_cols = st.columns(len(sessions))
        for idx, session in enumerate(sessions):
            with card_cols[idx]:
                render_session_card(
                    title=session.blinded_label,
                    badges=[
                        (f"Sequence {session.sequence}", "ink"),
                        (session.condition, "teal" if session.condition == "scaffolded" else "gold"),
                        (session.status, "ink"),
                    ],
                    summary="The same case is revisited under a different reasoning condition.",
                )
        selected_session_id = st.selectbox(
            "Choose a session",
            options=[session.id for session in sessions],
            format_func=lambda session_id: next(
                f"{session.blinded_label} | {session.condition} | sequence {session.sequence}"
                for session in sessions
                if session.id == session_id
            ),
        )
        session = container.repository.get_session(selected_session_id)
        simulation_case = container.sessions.get_session_case(session)

        cols = st.columns(4)
        cols[0].metric("Condition", session.condition)
        cols[1].metric("Status", session.status)
        cols[2].metric("Turns", len(container.sessions.get_session_turns(session.id)))
        cols[3].metric("Node", min(session.current_node_index + 1, len(simulation_case.nodes)))
        render_panel(
            simulation_case.title,
            (
                f"<p>{simulation_case.briefing}</p>"
                f"<p><strong>Authoring note:</strong> {' '.join(simulation_case.authoring_notes) if simulation_case.authoring_notes else 'No note recorded.'}</p>"
            ),
        )

        if not container.sessions.is_session_unlocked(participant, session):
            st.warning("This session remains locked until consent, release, and sequence requirements are met.")
            return

        transcript = container.sessions.build_node_transcript(session)
        for node, turns in transcript[: session.current_node_index]:
            with st.expander(f"Completed node: {node.title}", expanded=False):
                st.caption(node.context)
                render_transcript(turns, chunks, documents)

        if session.status in {"awaiting_reflection", "complete"}:
            reflection = next((item for item in container.repository.list_reflections(session.id)), None)
            st.subheader("Reflection and SUS")
            if reflection:
                st.write(reflection.reflection_text)
                st.caption(f"SUS score: {reflection.sus_score}")
            else:
                with st.form(f"reflection-{session.id}"):
                    reflection_text = st.text_area(simulation_case.nodes[-1].reflection_prompt, height=140)
                    sus_score = st.slider("System Usability Scale score", 0, 100, 80)
                    submitted = st.form_submit_button("Submit reflection")
                if submitted:
                    container.sessions.submit_reflection(user, session.id, reflection_text, sus_score)
                    st.rerun()
            return

        current_node = simulation_case.nodes[session.current_node_index]
        current_turns = transcript[session.current_node_index][1]
        left_col, right_col = st.columns([1.75, 1.0], gap="large")
        with left_col:
            render_panel(
                f"Current node: {current_node.title}",
                (
                    f"<p>{current_node.context}</p>"
                    f"<p><strong>Decision prompt:</strong> {current_node.decision_prompt}</p>"
                ),
            )
            render_transcript(current_turns, chunks, documents)
            with st.form(f"learner-turn-{session.id}"):
                learner_text = st.text_area(
                    "Your reasoning",
                    height=180,
                    placeholder="State your plan, then justify it with the value trade-offs you think matter.",
                )
                submitted = st.form_submit_button("Submit reasoning")
            if submitted:
                if not learner_text.strip():
                    st.error("Reasoning text is required.")
                else:
                    try:
                        container.sessions.submit_learner_turn(user, session.id, learner_text)
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        st.rerun()
        with right_col:
            st.markdown("#### AVBC anchors")
            for principle in container.references.principles_for_node(current_node):
                render_principle_card(
                    title=principle.title,
                    principle=principle.principle,
                    why=principle.why_it_matters,
                    source_title=principle.source_title,
                    source_url=principle.source_url,
                )
            st.markdown("#### Curated references")
            for document in container.references.documents_for_node(current_node):
                render_source_card(
                    title=document.title,
                    summary=document.summary,
                    citation=document.citation,
                    source_url=document.provenance_url,
                )

    with tab_followup:
        follow_up = next((item for item in container.repository.list_follow_ups(participant.id)), None)
        ready = participant.follow_up_due_at is not None and follow_up is None
        if follow_up:
            st.success("Follow-up already recorded.")
            st.write(follow_up.example)
        elif ready:
            with st.form(f"followup-{participant.id}"):
                awareness = st.radio(
                    "Did the sessions increase your awareness of value-based trade-offs?",
                    ["Yes", "No"],
                    horizontal=True,
                )
                applied = st.radio(
                    "Have you applied VCARE-SG reasoning without AI prompting?",
                    ["Yes", "No"],
                    horizontal=True,
                )
                example = st.text_area("Give one concrete example from practice.", height=140)
                submitted = st.form_submit_button("Submit follow-up")
            if submitted:
                container.sessions.submit_follow_up(user, awareness == "Yes", applied == "Yes", example)
                st.rerun()
        else:
            st.info("Follow-up opens only after both study sessions are complete.")


def _render_admin(container: ServiceContainer) -> None:
    participants = container.repository.list_participants()
    sessions = container.repository.list_sessions()
    complete_sessions = [session for session in sessions if session.status == "complete"]
    render_hero(
        "Study Admin Workspace",
        "Review the pilot state, inspect the curated corpus, and generate new case drafts against AVBC anchors instead of treating the case set as fixed forever.",
    )
    cols = st.columns(4)
    cols[0].metric("Participants", len(participants))
    cols[1].metric("Sessions", len(sessions))
    cols[2].metric("Completed", len(complete_sessions))
    cols[3].metric("Retrieval events", len(container.repository.list_retrieval_events()))
    st.download_button(
        "Download de-identified export",
        data=json.dumps(container.exports.export_bundle(), indent=2),
        file_name="vcare-prototype-study-export.json",
        mime="application/json",
    )

    tab_people, tab_sessions, tab_sources, tab_case_studio = st.tabs(
        ["Participants", "Sessions", "Sources", "Case Studio"]
    )
    with tab_people:
        for participant in participants:
            user = container.repository.get_user_by_id(participant.user_id)
            with st.expander(f"{user.display_name} | {user.email}", expanded=False):
                with st.form(f"participant-{participant.id}"):
                    consent_status = st.selectbox(
                        "Consent status",
                        ["pending", "consented", "declined"],
                        index=["pending", "consented", "declined"].index(participant.consent_status),
                    )
                    counterbalance_group = st.selectbox(
                        "Counterbalance group",
                        ["AB", "BA"],
                        index=["AB", "BA"].index(participant.counterbalance_group),
                    )
                    released = st.checkbox("Released to learner dashboard", value=participant.released)
                    submitted = st.form_submit_button("Save participant settings")
                if submitted:
                    container.sessions.update_participant_settings(
                        participant.id,
                        consent_status,
                        counterbalance_group,
                        released,
                    )
                    st.rerun()

    with tab_sessions:
        for session in sessions:
            case = container.repository.get_case(session.case_id)
            participant = next((item for item in participants if item.id == session.participant_id), None)
            user = container.repository.get_user_by_id(participant.user_id) if participant else None
            with st.container(border=True):
                st.markdown(f"**{session.blinded_label}** | {case.title if case else session.case_id}")
                st.caption(
                    f"{user.display_name if user else 'Unknown'} | {session.condition} | "
                    f"sequence {session.sequence} | {session.status}"
                )

    with tab_sources:
        for document in container.repository.list_source_documents():
            with st.expander(document.title, expanded=False):
                st.caption(document.citation)
                st.write(document.summary)
                related_chunks = [
                    chunk for chunk in container.repository.list_source_chunks() if chunk.document_id == document.id
                ]
                for chunk in related_chunks:
                    st.markdown(f"- {chunk.content}")
        st.markdown("#### AVBC principle set")
        for principle in container.references.principles:
            render_principle_card(
                title=principle.title,
                principle=principle.principle,
                why=principle.why_it_matters,
                source_title=principle.source_title,
                source_url=principle.source_url,
            )

    with tab_case_studio:
        st.markdown(
            "Use the curated AVBC principles and source summaries to draft new cases. "
            "If an OpenRouter API key is configured, the app will use the configured case-generator model. "
            "Otherwise it falls back to a deterministic template draft."
        )
        with st.form("case-generation-form"):
            title = st.text_input("Draft title", value="CAP discharge pressure variant")
            clinical_scenario = st.text_area(
                "Clinical scenario",
                value=(
                    "A junior doctor is managing a ward patient with improving CAP, conflicting family pressure for early discharge, "
                    "and a tendency to prolong IV therapy because it feels safer."
                ),
                height=140,
            )
            learning_tensions = st.text_area(
                "Learning tensions to foreground",
                value="Trade off safety versus inertia, broad therapy versus proportionality, and early discharge versus patient burden.",
                height=120,
            )
            submitted = st.form_submit_button("Generate case draft")
        if submitted:
            draft = container.case_generation.generate_case_draft(title, clinical_scenario, learning_tensions)
            st.session_state["vcare_case_draft"] = {
                "result": draft,
                "saved_path": None,
            }
            st.rerun()

        draft_state = st.session_state.get("vcare_case_draft")
        if draft_state:
            draft = draft_state["result"]
            render_panel(
                "Latest draft",
                (
                    f"<p><strong>Mode:</strong> {draft.generation_mode}</p>"
                    f"<p><strong>Model:</strong> {draft.model_id}</p>"
                    f"<p><strong>Title:</strong> {draft.simulation_case.title}</p>"
                    f"<p><strong>Briefing:</strong> {draft.simulation_case.briefing}</p>"
                ),
            )
            if draft.warnings:
                for warning in draft.warnings:
                    st.warning(warning)
            node_cols = st.columns(2)
            for index, node in enumerate(draft.simulation_case.nodes):
                with node_cols[index % 2]:
                    render_session_card(
                        title=node.title,
                        badges=[(tag, "ink") for tag in node.node_tags[:3]],
                        summary=node.decision_prompt,
                    )
                    for principle in container.references.principles_for_node(node, limit=2):
                        render_principle_card(
                            title=principle.title,
                            principle=principle.principle,
                            why=principle.why_it_matters,
                            source_title=principle.source_title,
                            source_url=principle.source_url,
                        )
            st.code(json.dumps(draft.raw_payload, indent=2), language="json")
            if st.button("Save draft into cases/"):
                saved_path = container.case_generation.save_case_draft(draft)
                st.session_state["vcare_case_draft"]["saved_path"] = str(saved_path)
                st.success(f"Saved draft to {saved_path}")
            elif draft_state.get("saved_path"):
                st.success(f"Saved draft to {draft_state['saved_path']}")


def render_application(container: ServiceContainer) -> None:
    inject_css()
    user = _current_user(container)
    if user is None:
        _render_login(container)
        return

    st.sidebar.button("Sign out", on_click=_logout)
    st.sidebar.markdown(f"**{user.display_name}**")
    st.sidebar.caption(user.role.replace("_", " ").title())
    if container.using_memory_fallback:
        st.sidebar.warning("Running on the in-memory fallback. Data is not durable.")

    if user.role == "trainee":
        _render_trainee(container, user)
    else:
        _render_admin(container)
