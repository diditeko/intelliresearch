from prompt_loader import load_prompt
from langchain_core.prompts import ChatPromptTemplate

prompt_text = load_prompt("research_agent", "key_finding")
prompt = ChatPromptTemplate.from_template(prompt_text)
print(prompt)