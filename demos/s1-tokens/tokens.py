import sys
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained("Qwen/Qwen3-0.6B")

sentences = sys.argv[1:] or ["Turn off the porch light.", "Släck lampan på verandan.", "چراغ ایوون رو خاموش کن."]
for sentence in sentences:
    ids = tokenizer(sentence)["input_ids"]
    print(f"{len(ids)} tokens: {sentence}")
    print("  pieces: ", [tokenizer.decode(i) for i in ids])
    print("  numbers:", ids)

print(f"Tokens in the list: {tokenizer.vocab_size:,}")
