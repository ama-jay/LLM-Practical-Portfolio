
import streamlit as st

from ingest import ingest_pdf, get_vectorstore
from rag_pipeline import ask_university

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="University AI Assistant",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 University AI Assistant")
st.caption(
    "Document-based University Knowledge System "
    "powered by RAG"
)


# --------------------------------------------------
# 2. HELPER FUNCTIONS
# --------------------------------------------------

def get_indexed_documents():
    """
    Retrieve indexed document information
    directly from ChromaDB.
    """

    vectorstore = get_vectorstore()

    data = vectorstore.get(
        include=["metadatas"]
    )

    documents = {}

    for metadata in data["metadatas"]:

        if not metadata:
            continue

        filename = metadata.get(
            "filename",
            "Unknown Document"
        )

        file_hash = metadata.get(
            "file_hash",
            filename
        )

        # Count chunks for each unique PDF
        if file_hash not in documents:
            documents[file_hash] = {
                "filename": filename,
                "chunks": 0
            }

        documents[file_hash]["chunks"] += 1

    return sorted(
        documents.values(),
        key=lambda doc: doc["filename"].lower()
    )


def unique_sources(sources):
    """
    Remove duplicate document/page references
    while preserving their original order.
    """

    seen = set()
    unique = []

    for source in sources:

        key = (
            source["document"],
            source["page"]
        )

        if key not in seen:
            seen.add(key)
            unique.append(source)

    return unique


def display_sources(sources):
    """
    Display source references beneath an answer.
    """

    if not sources:
        return

    with st.expander("📚 View Retrieved Sources"):

        for i, source in enumerate(
            unique_sources(sources),
            start=1
        ):

            st.write(
                f"[Source {i}] "
                f"{source['document']} "
                f"— Page {source['page']}"
            )


# --------------------------------------------------
# 3. INITIALIZE SESSION STATE
# --------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []


# --------------------------------------------------
# 4. SIDEBAR - DOCUMENT MANAGEMENT
# --------------------------------------------------

with st.sidebar:

    st.header("📚 Knowledge Base")

    st.write(
        "Upload university PDF documents "
        "to build your knowledge base."
    )

    uploaded_files = st.file_uploader(
        "Upload university PDF documents",
        type=["pdf"],
        accept_multiple_files=True
    )

    # Process uploaded PDFs
    if st.button(
        "Process Documents",
        type="primary",
        use_container_width=True
    ):

        if not uploaded_files:

            st.warning(
                "Please select at least one PDF."
            )

        else:

            progress = st.progress(0)

            for i, uploaded_file in enumerate(
                uploaded_files
            ):

                try:

                    with st.spinner(
                        f"Processing {uploaded_file.name}..."
                    ):

                        message = ingest_pdf(
                            uploaded_file
                        )

                    st.success(message)

                except Exception as e:

                    st.error(
                        f"Failed to process "
                        f"{uploaded_file.name}: {e}"
                    )

                progress.progress(
                    (i + 1) / len(uploaded_files)
                )

    st.divider()

    # ----------------------------------------------
    # 5. SHOW INDEXED DOCUMENTS
    # ----------------------------------------------

    st.subheader("📄 Indexed Documents")

    try:

        indexed_documents = (
            get_indexed_documents()
        )

        if indexed_documents:

            st.success(
                f"{len(indexed_documents)} "
                f"document(s) indexed"
            )

            total_chunks = sum(
                doc["chunks"]
                for doc in indexed_documents
            )

            st.metric(
                "Total Indexed Chunks",
                total_chunks
            )

            for doc in indexed_documents:

                st.write(
                    f"📄 {doc['filename']}"
                )

                st.caption(
                    f"{doc['chunks']} stored chunks"
                )

        else:

            st.info(
                "No documents indexed yet."
            )

    except Exception as e:

        st.error(
            f"Unable to read ChromaDB: {e}"
        )

    st.divider()

    # ----------------------------------------------
    # 6. CLEAR CHAT HISTORY
    # ----------------------------------------------

    if st.button(
        "🗑️ Clear Chat History",
        use_container_width=True
    ):

        st.session_state.messages = []

        st.rerun()


# --------------------------------------------------
# 7. MAIN CHAT INTERFACE
# --------------------------------------------------

st.header("💬 Ask the University Assistant")

st.write(
    "Ask questions about the information "
    "contained in your uploaded documents."
)

# Display previous conversation messages
for message in st.session_state.messages:

    with st.chat_message(
        message["role"]
    ):

        st.markdown(
            message["content"]
        )

        if message.get("sources"):

            display_sources(
                message["sources"]
            )


# --------------------------------------------------
# 8. CHAT INPUT
# --------------------------------------------------

question = st.chat_input(
    "Ask a question about the university..."
)

if question:

    # Store the user question
    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    # Display user question
    with st.chat_message("user"):

        st.markdown(question)

    # Generate assistant answer
    with st.chat_message("assistant"):

        with st.spinner(
            "Searching university documents..."
        ):

            try:

                result = ask_university(
                    question
                )

                answer = result["answer"]

                sources = result.get(
                    "sources",
                    []
                )

                # Display answer
                st.markdown(answer)

                # Display citations
                display_sources(sources)

                # Save answer in session history
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources
                })

            except Exception as e:

                st.error(
                    f"Unable to generate an answer: {e}"
                )


# --------------------------------------------------
# 9. FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "University AI Assistant | "
    "LangChain + Ollama + ChromaDB + Streamlit"
)
