from llama_parse import LlamaParse
from dotenv import load_dotenv
import glob
import os
from dotenv import load_dotenv
import asyncio
from pathlib import Path
import aiofiles
load_dotenv()

Llama = os.getenv("llmaparse")

system_prompt = """You are a document parsing assistant. Your goal is to extract clean, semantically meaningful chunks from this document.

Follow these rules:
1. Preserve key information, context, and structure (titles, headings, bullet points, tables).
2. Remove irrelevant elements such as page numbers, headers, and footers.
3. Rewrite complex sentences to be concise and clear.
4. Keep each chunk self-contained, ensuring it makes sense independently.
5. Maintain the original meaning and avoid adding hallucinated content.
6. If there are sections like tables, lists, or code, preserve their formatting.
7. Use a consistent writing style: professional, neutral, and easy to read.
8. Ensure all entities (names, dates, numbers) are preserved accurately.
9. Keep references to source sections (like headings) so chunks are context-rich.
"""
parser =LlamaParse(
    api_key=Llama,
    result_type="markdown",
    system_prompt=system_prompt,
    max_timeout=1000,
    verbose=True,
    language="en"
)

#worker
max_concurent =3 

output = "../../data/processed"
Path(output).mkdir(exist_ok=True)

file_paths = glob.glob("../../data/raw/*")

#for limit worker
semaphore = asyncio.Semaphore(max_concurent)

#function worker
async def parsed_file(file_path: str):
    async with semaphore:
        print(f"parsing : {file_path}")
        try:
            llma_docs = await parser.aload_data(file_path)
            full_text = "\n".join(doc.text for doc in llma_docs)
            save_path = Path(output) / f"{Path(file_path).stem}.md"
            async with aiofiles.open(save_path, "w", encoding="utf-8") as f:
                await f.write(full_text)

            print(f"✅ Saved: {save_path.name}")

        except Exception as e:
            print(f"parsing error {file_path}")

#orchestor
async def parsed_document():
    task =  [
        asyncio.create_task(parsed_file(file_path))
        for file_path in file_paths
    ]
    await asyncio.gather(*task, return_exceptions= True)

if __name__ == "__main__":
    asyncio.run(parsed_document())