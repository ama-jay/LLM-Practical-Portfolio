### **Lab 05 - RAG architecture 31/10/2026**



Develop a University AI Assistant using RAG to answer questions based on university PDF documents and explore advanced RAG techniques.



1. **Environment Setup**



* Created a Python virtual environment (rag_env).
* Installed required libraries including LangChain, ChromaDB, Streamlit, PyMuPDF and Sentence Transformers.
* Saved dependencies in requirements.txt.



![Environment Setup](screenshots/01_environment_setup.png)



**2. LLM and Embedding Model**



* Llama 3.2 3B - Generates answers using retrieved document content.
* Qwen3 Embedding 0.6B - Converts text into vector embeddings.
* Ollama - Runs the models locally.
* ChromaDB - Stores embeddings and supports similarity search



![Ollama Models](screenshots/02_ollama_models.png)



**3. Document Ingestion**



* Extracted text from PDF documents using PyMuPDF.
* Applied Recursive Character Text Splitting.
* Chunk size: 1000 characters.
* Chunk overlap: 150 characters.
* Generated embeddings and stored them in ChromaDB.
* Preserved document names and page numbers as metadata.
* Used SHA-256 hashing to prevent duplicate document ingestion.



![Document Ingestion](screenshots/03_document_ingestion.png)



**4. RAG Pipeline**



RAG workflow,



1 . Receive the user's question.

2 . Convert the question into an embedding.

3 . Retrieve relevant document chunks.

4 . Combine retrieved information with the user question.

5 . Generate an answer using Llama 3.2.

6. Return the answer with source references.



![RAG Terminal Testing](screenshots/04_rag_terminal_testing.png)



**5. Advanced RAG Techniques**



***Reranking***



* Used a CrossEncoder model to rank retrieved chunks according to their relevance to the user question.



***Query Expansion***



* Rewrote the original question using relevant academic terminology to improve document retrieval.



***Multi Hop Retrieval***



* Performed an additional retrieval step when more supporting information was required.



***Contextual Compression***



* Selected the three most relevant sentences or lines from each retrieved chunk to reduce unnecessary context.



![Advanced RAG Processing](screenshots/05_advanced_rag_processing.png)



**6. Advanced RAG Method Comparison**



* Implemented compare _rag.py to compare four RAG configurations using the same question and document collection.



*Test Question - What subjects are in the CS degree?*



|Method|Response Time|Observation|
|-|-|-|
|Reranking|93.63 s|Retrieved relevant modules but some module names were missing.|
|Reranking + Query Expansion|42.72 s|Included unrelated academic subjects.|
|Reranking + Query Expansion + Multi Hop|52.72 s|Generated the most relevant and detailed module list.|
|Reranking + Query Expansion + Multi Hop + Contextual Compression|35.10 s|Fastest observed response but missed important module details.|



Findings



* Reranking produced relevant but incomplete information.
* Query expansion introduced potentially irrelevant information.
* Multi hop retrieval produced a detailed answer containing 13 named modules.
* Contextual compression potentially removed important academic information.
* Method 3 produced the most usefull answer for the selected question.
* Method 4 recorded the lowest response time.



The comparison was based on one question further testing is required to confirm overall performance and factual accuracy.



[View Full Comparison Results](results/comparison_results.txt)



**7. Hallucination Testing**



* Tested the system with a question containing information that may not be available in the uploaded documents.
* The system was instructed to use only retrieved evidence and acknowledge insufficient information instead of inventing answers.



![Hallucination Testing](screenshots/06_hallucination_testing.png)



**9. Streamlit Chat Application**



Developed a University AI Assistant using Streamlit.



Features-



* Interactive interface.
* PDF document uploading.
* Chat history.
* Source references with document names and page numbers.
* Indexed document and chunk count display.
* Clear chat history option.



![Streamlit Interface](screenshots/07_streamlit_interface.png)



**Conclusion**



* Explored four advanced RAG techniques and compared their generated answers and response times. The experiment demonstrated that adding more advanced techniques does not always improve answer quality.



