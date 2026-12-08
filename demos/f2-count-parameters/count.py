import sys
from transformers import AutoModelForCausalLM, AutoTokenizer

name = "Qwen/Qwen3-0.6B"
tokenizer = AutoTokenizer.from_pretrained(name)
model = AutoModelForCausalLM.from_pretrained(name)

sentence = sys.argv[1] if len(sys.argv) > 1 else "Turn off the porch light."
ids = tokenizer(sentence)["input_ids"]
print(len(ids), "tokens:", [tokenizer.decode(i) for i in ids])

total = sum(p.numel() for p in model.parameters())
table = model.get_input_embeddings().weight.numel()
print(f"All parameters: {total:,}")
print(f"Word table:     {table:,}")
print(f"The 28 layers:  {total - table:,}")

for bits in (16, 8, 4):
    print(f"{bits:>2}-bit: {total * bits / 8 / 1e9:.2f} GB")
