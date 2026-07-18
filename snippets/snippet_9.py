from llm_guard import scan_prompt, scan_output

sanitized_prompt, is_valid_prompt = scan_prompt(raw_input)
sanitized_output, is_valid_output = scan_output(rendered_email)
if not (is_valid_prompt and is_valid_output):
    raise ValueError("blocked by guardrails")