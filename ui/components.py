from __future__ import annotations

import html

import streamlit as st


def inject_css() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"] {
          background:
            radial-gradient(circle at top right, rgba(15,118,110,0.08), transparent 28%),
            linear-gradient(180deg, #f8f4e8 0%, #fcfbf7 40%, #f3eee3 100%);
          color: #182026;
        }
        [data-testid="stHeader"] {
          background: transparent;
        }
        [data-testid="stSidebar"] {
          background:
            linear-gradient(180deg, #163332 0%, #204542 55%, #2e5451 100%);
          border-right: 1px solid rgba(255,255,255,0.08);
        }
        [data-testid="stSidebar"] * {
          color: #f3efe4 !important;
        }
        .block-container {
          padding-top: 2.2rem;
          padding-bottom: 3rem;
          max-width: 1280px;
        }
        .vcare-hero {
          border: 1px solid rgba(22,51,50,0.08);
          background:
            linear-gradient(135deg, rgba(255,255,255,0.96), rgba(247,242,229,0.94)),
            radial-gradient(circle at top right, rgba(15,118,110,0.12), transparent 34%);
          border-radius: 24px;
          padding: 1.4rem 1.5rem;
          box-shadow: 0 12px 40px rgba(28,44,52,0.08);
          margin-bottom: 1.1rem;
          color: #182026;
        }
        .vcare-hero h1 {
          margin: 0 0 0.35rem 0;
          font-size: 2.3rem;
          line-height: 1.05;
        }
        .vcare-hero p {
          margin: 0;
          color: #495867;
          max-width: 60rem;
          font-size: 1rem;
        }
        .vcare-banner {
          padding: 0.9rem 1rem;
          border-left: 4px solid #0f766e;
          background: rgba(236, 231, 213, 0.9);
          color: #182026;
          border-radius: 14px;
          margin-bottom: 1rem;
        }
        .vcare-panel {
          border: 1px solid rgba(22,51,50,0.08);
          border-radius: 20px;
          background: rgba(255,255,255,0.88);
          box-shadow: 0 10px 34px rgba(28,44,52,0.06);
          padding: 1rem 1.05rem;
          margin-bottom: 1rem;
          color: #182026;
        }
        .vcare-panel h3, .vcare-panel h4 {
          margin-top: 0;
          margin-bottom: 0.4rem;
        }
        .vcare-kpi {
          border: 1px solid rgba(22,51,50,0.08);
          border-radius: 16px;
          background: linear-gradient(180deg, #fffdf8 0%, #f4efe3 100%);
          padding: 0.9rem 1rem;
          min-height: 96px;
          color: #182026;
        }
        .vcare-kpi .label {
          display: block;
          color: #62707c;
          font-size: 0.85rem;
          margin-bottom: 0.35rem;
        }
        .vcare-kpi .value {
          font-size: 1.5rem;
          font-weight: 700;
        }
        .vcare-session-card {
          border: 1px solid rgba(22,51,50,0.08);
          border-radius: 18px;
          background: rgba(255,255,255,0.92);
          padding: 0.9rem 1rem;
          color: #182026;
          margin-bottom: 0.8rem;
        }
        .vcare-session-title {
          font-weight: 700;
          margin-bottom: 0.4rem;
        }
        .vcare-badge {
          display: inline-block;
          padding: 0.2rem 0.55rem;
          border-radius: 999px;
          font-size: 0.76rem;
          font-weight: 700;
          letter-spacing: 0.02em;
          margin-right: 0.35rem;
          margin-bottom: 0.35rem;
        }
        .vcare-badge.teal {
          background: rgba(15,118,110,0.12);
          color: #0f5f58;
        }
        .vcare-badge.gold {
          background: rgba(174,118,18,0.12);
          color: #895e12;
        }
        .vcare-badge.ink {
          background: rgba(52,73,94,0.10);
          color: #314353;
        }
        .vcare-turn {
          border: 1px solid rgba(22,51,50,0.08);
          border-radius: 18px;
          padding: 1rem 1rem 0.85rem 1rem;
          margin-bottom: 0.8rem;
          background: #fffdf8;
          color: #182026;
          box-shadow: 0 6px 18px rgba(28,44,52,0.04);
        }
        .vcare-turn.system {
          background: linear-gradient(180deg, #eef9f6 0%, #f8fffd 100%);
          border-color: rgba(15,118,110,0.18);
          color: #143231;
        }
        .vcare-turn .meta {
          color: #55616d;
          font-size: 0.84rem;
          margin-bottom: 0.55rem;
          display: flex;
          gap: 0.4rem;
          align-items: center;
          flex-wrap: wrap;
        }
        .vcare-turn .body {
          color: inherit;
          line-height: 1.55;
        }
        .vcare-evidence {
          border: 1px solid rgba(15,118,110,0.12);
          background: rgba(15,118,110,0.04);
          border-radius: 14px;
          padding: 0.75rem 0.85rem;
          margin-top: 0.65rem;
          color: #143231;
        }
        .vcare-principle {
          border: 1px solid rgba(22,51,50,0.08);
          border-radius: 16px;
          background: linear-gradient(180deg, #fffdf7 0%, #f4efe4 100%);
          padding: 0.9rem;
          color: #182026;
          margin-bottom: 0.8rem;
        }
        .vcare-principle .eyebrow {
          color: #0f766e;
          font-size: 0.78rem;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.04em;
        }
        .vcare-principle h4 {
          margin: 0.25rem 0 0.35rem 0;
          font-size: 1rem;
        }
        .vcare-principle p {
          margin: 0.2rem 0;
          color: #314353;
        }
        .vcare-source {
          border-left: 3px solid #0f766e;
          padding-left: 0.75rem;
          margin-bottom: 0.85rem;
          color: #182026;
        }
        .stTextArea textarea, .stTextInput input {
          background: #fffdf7 !important;
          color: #182026 !important;
          border-radius: 14px !important;
          border: 1px solid rgba(22,51,50,0.12) !important;
        }
        .stSelectbox [data-baseweb="select"], .stMultiSelect [data-baseweb="select"] {
          background: #fffdf7;
        }
        .stButton>button, .stDownloadButton>button {
          border-radius: 999px;
          border: 0;
          background: linear-gradient(135deg, #0f766e 0%, #2a9384 100%);
          color: #ffffff;
          font-weight: 700;
          padding-left: 1rem;
          padding-right: 1rem;
          box-shadow: 0 8px 24px rgba(15,118,110,0.18);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="vcare-hero">
          <h1>{html.escape(title)}</h1>
          <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_panel(title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="vcare-panel">
          <h3>{html.escape(title)}</h3>
          <div>{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(label: str, value: str) -> None:
    st.markdown(
        f"""
        <div class="vcare-kpi">
          <span class="label">{html.escape(label)}</span>
          <span class="value">{html.escape(value)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_session_card(title: str, badges: list[tuple[str, str]], summary: str) -> None:
    badges_html = "".join(
        f'<span class="vcare-badge {html.escape(tone)}">{html.escape(label)}</span>'
        for label, tone in badges
    )
    st.markdown(
        f"""
        <div class="vcare-session-card">
          <div class="vcare-session-title">{html.escape(title)}</div>
          <div>{badges_html}</div>
          <div>{html.escape(summary)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_principle_card(title: str, principle: str, why: str, source_title: str, source_url: str) -> None:
    st.markdown(
        f"""
        <div class="vcare-principle">
          <div class="eyebrow">AVBC Anchor</div>
          <h4>{html.escape(title)}</h4>
          <p>{html.escape(principle)}</p>
          <p><strong>Why it matters:</strong> {html.escape(why)}</p>
          <p><strong>Source:</strong> <a href="{html.escape(source_url)}" target="_blank">{html.escape(source_title)}</a></p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_source_card(title: str, summary: str, citation: str, source_url: str) -> None:
    st.markdown(
        f"""
        <div class="vcare-source">
          <div><strong>{html.escape(title)}</strong></div>
          <div>{html.escape(summary)}</div>
          <div><a href="{html.escape(source_url)}" target="_blank">{html.escape(citation)}</a></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_transcript(turns, chunk_lookup: dict[str, object], document_lookup: dict[str, object]) -> None:
    if not turns:
        st.info("No turns captured for this node yet.")
        return
    for turn in turns:
        css_class = "system" if turn.actor == "system" else "learner"
        escaped_body = html.escape(turn.body).replace("\n", "<br>")
        evidence_html = ""
        if turn.retrieved_chunk_ids:
            citations = []
            for chunk_id in turn.retrieved_chunk_ids:
                chunk = chunk_lookup.get(chunk_id)
                if chunk is None:
                    continue
                document = document_lookup.get(chunk.document_id)
                title = document.title if document else chunk.heading
                citation = document.citation if document else chunk.heading
                source_url = document.provenance_url if document else "#"
                citations.append(
                    f"<div class='vcare-evidence'><strong>{html.escape(title)}</strong><br>"
                    f"{html.escape(chunk.content)}<br>"
                    f"<a href='{html.escape(source_url)}' target='_blank'>{html.escape(citation)}</a></div>"
                )
            evidence_html = "".join(citations)
        st.markdown(
            (
                f"<div class='vcare-turn {css_class}'><div class='meta'>"
                f"<span class='vcare-badge {'teal' if turn.actor == 'system' else 'gold'}'>{html.escape(turn.actor.title())}</span>"
                f"<span>{html.escape(turn.turn_type)}</span>"
                f"<span>{html.escape(turn.scaffold_level)}</span>"
                f"</div><div class='body'>{escaped_body}</div>{evidence_html}</div>"
            ),
            unsafe_allow_html=True,
        )
