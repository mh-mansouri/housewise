import sys
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

name = "Qwen/Qwen3-0.6B"
tokenizer = AutoTokenizer.from_pretrained(name)
model = AutoModelForCausalLM.from_pretrained(name)
table = model.get_input_embeddings().weight.detach().float()   # the word table: one row per token
rows = torch.nn.functional.normalize(table, dim=1)              # same rows, each scaled to length 1

for word in sys.argv[1:] or ["lamp", "kitchen", "cold"]:
    ids = tokenizer(" " + word)["input_ids"]                    # with a space, as in the middle of a sentence
    if len(ids) > 1:
        print(f"{word}: {len(ids)} pieces {[tokenizer.decode(i) for i in ids]}, no row of its own")
        continue
    row = table[ids[0]]
    print(f"{word}: token {ids[0]}, a row of {len(row)} numbers: {[round(x, 3) for x in row[:4].tolist()]} ...")
    scores = rows @ rows[ids[0]]                                # 1 = same direction, 0 = nothing in common
    best = scores.topk(9)
    for score, i in zip(best.values[1:], best.indices[1:]):
        print(f"   {score:.2f}  {tokenizer.decode(i)}")
