# Streamlit web page where you paste code and see the review.
# Run with: streamlit run ui/streamlit_app.py  (the API must be running too)
import os

import requests
import streamlit as st

# Where the FastAPI server is. Change it with the API_URL environment variable.
API_URL = os.getenv("API_URL", "http://localhost:8000")

# Reviews call the LLM and Docker, so they can take a while.
REQUEST_TIMEOUT_SECONDS = 300

EXAMPLE_CODE = """def average(numbers):
    return sum(numbers) / len(numbers)
"""

st.set_page_config(page_title="Code Review Helper", page_icon="🔍")
st.title("🔍 Code Review Helper")
st.write("Paste some Python code and click **Review**.")

code = st.text_area("Your Python code", value=EXAMPLE_CODE, height=300)


def show_bug(bug: dict) -> None:
    """Show one bug as a collapsible box."""
    with st.expander(f"Line {bug['line']}: {bug['problem']}"):
        st.markdown(f"**Fix:** {bug['fix']}")
        if bug.get("test_code"):
            st.markdown("**Test:**")
            st.code(bug["test_code"], language="python")


if st.button("Review", type="primary"):
    # 1. Send the code to our API and wait for the answer.
    with st.spinner("Reviewing... this can take a minute."):
        try:
            response = requests.post(
                f"{API_URL}/review",
                json={"code": code},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.ConnectionError:
            st.error(f"Can't reach the API at {API_URL}. Is it running?")
            st.stop()
        except requests.Timeout:
            st.error("The review took too long. Try shorter code.")
            st.stop()

    # 2. Show the API's error message if something went wrong.
    if response.status_code != 200:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:  # the error wasn't JSON
            detail = response.text
        st.error(f"Error {response.status_code}: {detail}")
        st.stop()

    report = response.json()
    confirmed = [bug for bug in report["bugs"] if bug["status"] == "confirmed"]
    possible = [bug for bug in report["bugs"] if bug["status"] != "confirmed"]
    style_issues = report["style_issues"]

    # 3. Show the three sections.
    st.header(f"✅ Confirmed bugs ({len(confirmed)})")
    st.caption("A test written for these bugs failed in the sandbox.")
    if not confirmed:
        st.write("None.")
    for bug in confirmed:
        show_bug(bug)

    st.header(f"⚠️ Possible bugs ({len(possible)})")
    st.caption("Found by the AI but not proven by a test.")
    if not possible:
        st.write("None.")
    for bug in possible:
        show_bug(bug)

    st.header(f"🎨 Style issues ({len(style_issues)})")
    st.caption("Found by the ruff linter.")
    if not style_issues:
        st.write("None.")
    for issue in style_issues:
        st.write(f"- **Line {issue['line']}:** {issue['message']}")
