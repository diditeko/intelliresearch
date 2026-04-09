import glob
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from collections import Counter
from pathlib import Path

_THIS_DIR = Path(__file__).parent.resolve()
DEFAULT_PATH = str(_THIS_DIR.parent.parent / "data" / "processed" / "*")

def chunking_document(path=DEFAULT_PATH, chunk_size=2048, chunk_overlap=128):
    files = glob.glob(path)
    print(files)
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size,chunk_overlap=chunk_overlap)
    document =[]

    for file_path in files:
        #ambil semua isi file md
        with open(file_path,"r", encoding="utf-8") as f:
            content = f.read()
        #bungkus jadi document
        doc = Document(page_content= content, metadata={"source" : file_path})
        document.append(doc)
        #split smua doc jadi chunk
        # print(document)
    doc_chunk = text_splitter.split_documents(document)
    print(f"total chunks: {len(doc_chunk)}")
    ## Cek 10 chunk terakhir
    # for i, doc in enumerate(doc_chunk[-10:], start=len(doc_chunk)-10):
    #     print(f"Chunk {i} metadata:", doc.metadata)
        
    #Distribusi chunk per file
    # counter = Counter(doc.metadata["source"] for doc in doc_chunk)
    # for source, count in counter.items():
    #     print(f"{Path(source).name}: {count}")


    return doc_chunk
    

if __name__ == "__main__":
    chunking_document()