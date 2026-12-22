import sys
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

name = "Qwen/Qwen3-0.6B"
tokenizer = AutoTokenizer.from_pretrained(name)
model = AutoModelForCausalLM.from_pretrained(name)
table = model.get_input_embeddings().weight                     # the word table: one row per token

question = sys.argv[1] if len(sys.argv) > 1 else "It's hot. Should I turn on the fan or the heater? One word only."
chat = [{"role": "user", "content": question}]
text = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True, enable_thinking=False)
tokens = tokenizer(text)["input_ids"]
answer = []

while len(answer) < 20:
    with torch.no_grad():
        arrow = model.model(input_ids=torch.tensor([tokens + answer])).last_hidden_state[0, -1]   # after the last layer
        scores = table @ arrow                                  # compared with every row: one score each
    chances = torch.softmax(scores, dim=-1)                     # scores into chances that add up to 100%
    best = chances.topk(5)
    print(f"pick {len(answer) + 1}: " + ", ".join(
        f"{tokenizer.decode(i)!r} {c:.0%} (score {scores[i]:.1f})" for c, i in zip(best.values, best.indices)))
    answer.append(int(best.indices[0]))                         # no dice here: always the top one
    if answer[-1] == tokenizer.eos_token_id:                    # the "I'm done" token won: stop
        break

print("answer:", tokenizer.decode(answer, skip_special_tokens=True))
