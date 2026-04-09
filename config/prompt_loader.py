from pathlib import Path

def load_prompt(agent_name: str, prompt_type: str) -> str:
    base_path = Path(__file__).parent / "prompt"
    prompt_path = base_path / agent_name / f"{prompt_type}.txt"

    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read()