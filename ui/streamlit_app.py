"""Streamlit chat and saved-answer evaluation for Meridian Vale."""
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import streamlit as st

from api_client import ApiError, post, request_json

st.set_page_config(page_title="Meridian Vale Handbook Assistant", page_icon="🎓")


SAMPLE_QUESTIONS = (
    ("Admissions", "When do B.Tech applications close for 2027 entry?"),
    ("Fees", "What is the first-year cost for B.Tech ECE with twin-sharing housing?"),
    ("Placements", "What percentage of B.Tech ECE placement seekers were placed in 2027?"),
    ("Campus life", "Can first-year students join the robotics society?"),
)


def day_period():
    try:
        timezone = ZoneInfo(st.context.timezone or "Asia/Kolkata")
    except (ValueError, ZoneInfoNotFoundError):
        timezone = ZoneInfo("Asia/Kolkata")
    hour = datetime.now(timezone).hour
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    return "evening"


def format_date(value):
    parsed = date.fromisoformat(value)
    return f"{parsed.day} {parsed:%B %Y}"


@st.cache_data(ttl=60, show_spinner=False)
def load_coverage():
    return request_json("coverage")


st.title(f"Good {day_period()}")
st.write("I’m the Meridian Vale handbook assistant. Ask about admissions, fees, programmes, placements, or campus life.")
try:
    coverage = load_coverage()
except ApiError:
    st.caption("Handbook coverage is unavailable. Check that the API is running.")
else:
    editions = ", ".join(year.replace("-", "–") for year in coverage["academic_years"])
    details = [f"Handbook edition **{editions}**" if editions else "Handbook edition unavailable"]
    if snapshot := coverage["latest_document_snapshot"]:
        details.append(f"Latest dated guide snapshot **{format_date(snapshot)}**")
    if cutoff := coverage["latest_placement_reporting_cutoff"]:
        details.append(f"Placement reporting through **{format_date(cutoff)}**")
    st.caption(" · ".join(details))
    st.caption("Answers use the published handbook collection. Individual policies and reports can have their own effective dates.")

turns = st.session_state.setdefault("turns", [])
grades = st.session_state.setdefault("grades", {})


def show_answer(result):
    exchange_id = result["exchange_id"]
    with st.chat_message("assistant"):
        st.markdown(result["reply"])
        if result["sources"]:
            with st.expander("Handbook sources"):
                for number, source in enumerate(result["sources"], 1):
                    st.markdown(f"**[{number}] {source['file']} · page {source['page']}**")
                    st.caption(source["section"])
                    st.text(source["quote"])
        if result.get("kind") == "welcome":
            return
        with st.expander("Evaluate this reply"):
            with st.form(f"eval-{exchange_id}"):
                reference = st.text_area("Expected answer (optional for a matching evaluation case)")
                kind = st.selectbox("Expected response", ["answer", "clarify", "unanswered"])
                submitted = st.form_submit_button("Grade saved reply")
            if submitted:
                payload = {"exchange_id": exchange_id}
                if reference.strip():
                    payload.update(expected_answer=reference.strip(), type=kind)
                try:
                    with st.spinner("Grading the saved reply…"):
                        grades[exchange_id] = post("eval", payload)
                except ApiError as exc:
                    st.error(str(exc))
            if exchange_id in grades:
                grade = grades[exchange_id]
                st.write(grade["outcome"].capitalize(), grade["judge"]["reason"])
                st.json(grade["dimensions"])


def show_question(question):
    with st.chat_message("user"):
        st.write(question)


for question, result in turns:
    show_question(question)
    show_answer(result)

suggestion = None
if not turns or turns[-1][1].get("kind") == "welcome":
    st.subheader("Try a question")
    for label, sample in SAMPLE_QUESTIONS:
        if st.button(sample, key=f"sample-{label}"):
            suggestion = sample

typed_question = st.chat_input("Ask a handbook question")
if question := typed_question or suggestion:
    show_question(question)
    substantive = [(prior, reply) for prior, reply in turns if reply.get("kind") != "welcome"]
    history = [message for prior, reply in substantive[-3:] for message in (
        {"role": "user", "content": prior},
        {"role": "assistant", "content": reply["reply"]},
    )]
    try:
        with st.spinner("Searching the handbooks…"):
            result = post("ask", {"question": question, "history": history})
    except ApiError as exc:
        st.error(str(exc))
    else:
        turns.append((question, result))
        st.rerun()
