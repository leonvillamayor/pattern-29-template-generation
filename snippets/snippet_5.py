from openai import OpenAI

client = OpenAI()
resp = client.chat.completions.create(
    model="gpt-4o-mini",
    temperature=0,
    seed=42,
    logprobs=True,
    top_logprobs=5,
    messages=[
        {"role": "system", "content": "Redactas notas de bienvenida formales y calidas."},
        {"role": "user", "content": f"Destino: {city}. Idioma: {lang}. "
                                   f"Incluye placeholders [CUSTOMER_NAME] y [TOUR_GUIDE]."}
    ],
)

tokens = resp.choices[0].logprobs.content
flagged = [t for t in tokens if top_prob(t) < 0.37]