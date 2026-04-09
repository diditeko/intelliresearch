import os
from langchain_classic.retrievers.contextual_compression import ContextualCompressionRetriever
from langchain_community.document_compressors import FlashrankRerank
from dotenv import load_dotenv

load_dotenv()

MODEL_NAME = os.getenv("model_reranker")

def build_reranker(base_retriever,model_name=MODEL_NAME,k=10):
    compressor = FlashrankRerank(model=model_name,top_n=5) #compressor = mesin pencari document
    # retriever = qdrant.as_retriever(search_kwargs={"k":k}) #retrievr ini rerankernya
    compressor_retriever = ContextualCompressionRetriever(base_compressor=compressor, base_retriever=base_retriever)

    return compressor_retriever