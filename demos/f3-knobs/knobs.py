import sys
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

name = "Qwen/Qwen3-0.6B"
tokenizer = AutoTokenizer.from_pretrained(name)
model = AutoModelForCausalLM.from_pretrained(name)

question = sys.argv[1] if len(sys.argv) > 1 else "Give my porch light a short, friendly name. Reply with the name only."
chat = [{"role": "user", "content": question}]
text = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True, enable_thinking=False)
inputs = tokenizer(text, return_tensors="pt")

# 1. The model's chances for its first token, at three temperatures
with torch.no_grad():
    scores = model(**inputs).logits[0, -1]
for t in (0.5, 1.0, 2.0):
    chances = torch.softmax(scores / t, dim=-1)
    top = chances.topk(5)
    words = ", ".join(f"{tokenizer.decode(i)!r} {c:.0%}" for c, i in zip(top.values, top.indices))
    kept = int((chances.sort(descending=True).values.cumsum(0) < 0.9).sum()) + 1
    print(f"temperature {t}: {words} | top-p 0.9 keeps {kept} tokens")

# 2. The same question, three times each
def ask(**knobs):
    out = model.generate(**inputs, max_new_tokens=12, **knobs)
    return tokenizer.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()

print("temperature 0:  ", [ask(do_sample=False) for _ in range(3)])
for t in (0.7, 1.5):
    answers = []
    for seed in range(3):
        torch.manual_seed(seed)                                  # same seed, same dice: you get our answers
        answers.append(ask(do_sample=True, temperature=t, top_p=1.0, top_k=0))
    print(f"temperature {t}:", answers)

# 3. The room: memory for every token the model keeps in mind
c = model.config
per_token = 2 * c.num_hidden_layers * c.num_key_value_heads * c.head_dim * 2   # keys + values, 2 bytes each
print(f"Room per token: {per_token:,} bytes")
print(f"Full room, 32,768 tokens: {per_token * 32768 / 1e9:.2f} GB")
