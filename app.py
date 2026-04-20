from __future__ import annotations

import streamlit as st

from vcare_app.services import build_service_container
from vcare_app.ui import render_application

st.set_page_config(page_title="VCARE-SG Prototype v1", page_icon=":stethoscope:", layout="wide")


@st.cache_resource(show_spinner=False)
def get_container():
    try:
        secrets = dict(st.secrets)
    except Exception:
        secrets = None
    return build_service_container(secrets)


render_application(get_container())

