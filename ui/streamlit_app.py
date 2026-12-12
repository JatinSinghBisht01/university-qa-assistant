"""Streamlit chat and saved-answer evaluation for Meridian Vale."""
import streamlit as st

from api_client import ApiError, post

st.set_page_config(page_title="Meridian Vale Handbook Assistant", page_icon="🎓")
st.title("Meridian Vale Handbook Assistant")
st.caption("Ask about admissions, fees, programmes, placements, or campus life.")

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

if question := st.chat_input("Ask a handbook question"):
    show_question(question)
    history = [message for prior, reply in turns[-3:] for message in (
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
