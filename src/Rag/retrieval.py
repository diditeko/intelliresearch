from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_anthropic import ChatAnthropic

from src.Rag.chunking import chunking_document
from src.Rag.rerangker import build_reranker
from src.Rag.embedding import get_or_create_qdrant

import pickle
from pathlib import Path

import os
from dotenv import load_dotenv

load_dotenv()

claude = os.getenv("claude_apikey")
llm_model = os.getenv("llm_model")

prompt_template = """
You are a helpful AI assistant.
Use the following pieces of information to answer the user's question.
If you don't know the answer, just say that you don't know.

Context:
{context}

Question:
{question}

Answer the question clearly and concisely.
"""

BM25_CACHE = str(Path(__file__).parent.resolve() / "bm25_docs.pkl")

def get_cache():
    if Path(BM25_CACHE).exists():
        print(f"Loading cached documents from {BM25_CACHE}")
        with open(BM25_CACHE, 'rb') as f:
            return pickle.load(f)
    else:
        docs = chunking_document()
        with open(BM25_CACHE, 'wb') as f:
            pickle.dump(docs, f)
        return docs
    
def build_retriever_lcel(llm=None):

    if llm is None:
        llm = ChatAnthropic(
            temperature=0,
            model = llm_model,
            api_key= claude
        )


    prompt = PromptTemplate(
        template=prompt_template,
        input_variables=["context", "question"]
    )

    qdrant = get_or_create_qdrant()
    #vector retriever
    vector_retriever = qdrant.as_retriever(
        search_kwargs={"k": 10}
    )

    #bm25
    docs = get_cache()
    bm25_retriever = BM25Retriever.from_documents(docs)
    bm25_retriever.k = 10

    #hybrid_retriever
    hybrid_retriever = EnsembleRetriever(
        retrievers=[vector_retriever, bm25_retriever],
        weights=[0.4, 0.6]
    )
    retriever = build_reranker(hybrid_retriever)

    def format_docs(docs):
        return "\n\n".join(doc.page_content for doc in docs)
    
    #LCEL CHAIN
    rag_chain = (
        {
            "context": retriever | format_docs,
            "question": RunnablePassthrough()
        }
        | prompt
        | llm
        | StrOutputParser()
    )

    return rag_chain

if __name__ == "__main__":
    tes = build_retriever_lcel()
    question = "What is Tesla business model?"
    answer = tes.invoke(question)

    print(answer)