import torch
from transformers import AutoModelForCausalLM

model = AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-0.6B", dtype=torch.bfloat16)

# llama.cpp's Q8_0 and Q4_0: blocks of 32 weights, one 16-bit scale per block
def q8_0(w):
    b = w.reshape(-1, 32)
    d = b.abs().amax(1, keepdim=True) / 127
    return ((b / d).nan_to_num().round() * d.half().float()).reshape(w.shape)

def q4_0(w):
    b = w.reshape(-1, 32)
    biggest = b.gather(1, b.abs().argmax(1, keepdim=True))       # largest by size, sign kept
    d = biggest / -8
    q = (b / d).nan_to_num().add(8.5).floor().clamp(0, 15)        # 16 steps: 0..15
    return ((q - 8) * d.half().float()).reshape(w.shape)

# 1. Six real weights, before and after
w = model.model.layers[0].mlp.down_proj.weight.float()
print("16-bit:", " ".join(f"{x:+.4f}" for x in w[0, :6]))
print(" 8-bit:", " ".join(f"{x:+.4f}" for x in q8_0(w)[0, :6]))
print(" 4-bit:", " ".join(f"{x:+.4f}" for x in q4_0(w)[0, :6]))

# 2. How far off, on average, over every weight in the 28 layers
count, size, off8, off4 = 0, 0.0, 0.0, 0.0
with torch.no_grad():
    for name, p in model.model.layers.named_parameters():
        if p.dim() == 2:
            w = p.float()
            count += w.numel()
            size += w.abs().sum().item()
            off8 += (w - q8_0(w)).abs().sum().item()
            off4 += (w - q4_0(w)).abs().sum().item()
print(f"{count:,} weights; on average off by {off8 / size:.1%} (8-bit), {off4 / size:.1%} (4-bit)")
