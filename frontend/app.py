import uuid

import requests
import streamlit as st

# --- Configuration ---
BACKEND_URL = "http://localhost:8000"

st.set_page_config(
    page_title="Hybrid RAG Chat",
    layout="wide",
)


# --- Session State ---
def initialize_state():
    if "messages" not in st.session_state:
        st.session_state.messages = []

    if "documents" not in st.session_state:
        st.session_state.documents = []

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())


# --- Backend API Helpers ---
def load_documents():
    try:
        response = requests.get(f"{BACKEND_URL}/documents")
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        st.error(f"Could not load documents: {error}")
        return []

    if isinstance(data, dict):
        return data.get("documents", [])

    if isinstance(data, list):
        return data

    return []


def upload_pdf(file):
    files = {
        "file": (
            file.name,
            file.getvalue(),
            "application/pdf",
        )
    }

    response = requests.post(f"{BACKEND_URL}/upload", files=files)
    response.raise_for_status()
    return response.json()


def delete_document(document_id):
    response = requests.delete(f"{BACKEND_URL}/documents/{document_id}")
    response.raise_for_status()
    return response.json()


def ask_question(question):
    payload = {
        "question": question,
        "session_id": st.session_state.session_id,
    }

    response = requests.post(f"{BACKEND_URL}/chat", json=payload)
    response.raise_for_status()
    return response.json()


# --- UI Components ---
def render_sources(sources):
    for source in sources:
        label = source.get("filename", "Source")
        with st.expander(label):
            st.write(source.get("text", ""))


def render_sidebar():
    with st.sidebar:
        st.title("Documents")

        uploaded_file = st.file_uploader("Choose a PDF", type=["pdf"])

        if uploaded_file is not None:
            if st.button("Upload", width="stretch"):
                with st.spinner("Uploading and indexing..."):
                    try:
                        upload_pdf(uploaded_file)
                        st.toast(f"Uploaded {uploaded_file.name}")
                        st.session_state.documents = load_documents()
                        st.rerun()
                    except requests.RequestException as error:
                        st.error(f"Upload failed: {error}")

        st.divider()
        st.subheader("Indexed documents")

        if not st.session_state.documents:
            st.caption("No documents yet. Upload a PDF to get started.")
        else:
            for doc in st.session_state.documents:
                col_name, col_delete = st.columns([4, 1])
                col_name.write(doc.get("filename", "Unnamed"))

                if col_delete.button(
                    "🗑️",
                    key=f"delete_{doc['document_id']}",
                    help="Delete document",
                ):
                    try:
                        delete_document(doc["document_id"])
                        st.session_state.documents = load_documents()
                        st.rerun()
                    except requests.RequestException as error:
                        st.error(f"Delete failed: {error}")

        st.divider()

        if st.button("New Chat", width="stretch"):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.rerun()


def render_chat():
    st.title("HYBRID RAG Chat")
    st.caption(
        "Ask questions about your uploaded PDFs. "
        "Answers run fully on your machine."
    )

    if not st.session_state.messages:
        st.info(
            "Welcome! Upload a PDF from the sidebar, "
            "then ask a question below."
        )
        st.markdown(
            "Try asking:\n"
            "- What is this document about?\n"
        )

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant" and message.get("sources"):
                render_sources(message["sources"])

    if question := st.chat_input("Ask a question about your documents..."):
        st.session_state.messages.append(
            {
                "role": "user",
                "content": question,
            }
        )

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            placeholder = st.empty()

            with st.spinner("Thinking..."):
                try:
                    result = ask_question(question)
                    answer = result.get("answer", "")
                    sources = result.get("sources", [])
                except requests.RequestException as error:
                    answer = f"Sorry, something went wrong: {error}"
                    sources = []

            placeholder.markdown(answer)

            if sources:
                render_sources(sources)

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                }
            )


# --- Entry Point ---
def main():
    initialize_state()
    st.session_state.documents = load_documents()

    render_sidebar()
    render_chat()

    st.divider()
    st.caption("Powered by Streamlit, FastAPI, Qdrant, Ollama")


if __name__ == "__main__":
    main()
