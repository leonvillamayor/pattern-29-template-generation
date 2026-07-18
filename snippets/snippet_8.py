def audit_template(tpl: str, rubric: dict) -> float:
    prompt = JUDGE_PROMPT.format(tpl=tpl, rubric=rubric)
    return judge_llm.generate(prompt).score