"""S8 demo: a small "student" model taught by DeepSeek-R1 vs a plain model of the same size.

Asks both models the same Housewise question and prints the answer, how many tokens it wrote and how long it took.
DeepSeek-R1-Distill-Qwen-1.5B writes its thinking first (between <think> and </think>), then the answer.

  python -X utf8 student.py                       # the English question
  python -X utf8 student.py "your own question"   # any question, any language
  python -X utf8 student.py --runs 3              # 3 runs each, for the speed number (rule d10)
"""
import argparse
import platform
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODELS = [
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",  # the student: Qwen2.5-Math-1.5B taught with DeepSeek-R1's examples
    "Qwen/Qwen2.5-1.5B-Instruct",                 # a plain chat model of the same size, for comparison
]
QUESTION = "The room is 28 °C. Should I turn on the fan or the heater? Answer in one word."

parser = argparse.ArgumentParser()
parser.add_argument("question", nargs="?", default=QUESTION)
parser.add_argument("--runs", type=int, default=1)
parser.add_argument("--max-tokens", type=int, default=1024)
args = parser.parse_args()

print(f"machine: {platform.processor() or platform.machine()}, {torch.get_num_threads()} threads, torch {torch.__version__}")
print(f"question: {args.question}\n")

for name in MODELS:
    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float32)   # float32: fastest on most CPUs
    chat = [{"role": "user", "content": args.question}]                        # DeepSeek: no system prompt
    ids = tokenizer.apply_chat_template(chat, add_generation_prompt=True, return_tensors="pt")
    if not torch.is_tensor(ids):
        ids = ids["input_ids"]
    for run in range(1, args.runs + 1):
        torch.manual_seed(run)                                                 # same seed, same answer on this machine
        start = time.perf_counter()
        with torch.no_grad():
            out = model.generate(ids, max_new_tokens=args.max_tokens, do_sample=True,
                                 temperature=0.6, top_p=0.95)                  # DeepSeek's advice for R1 models
        seconds = time.perf_counter() - start
        new = out[0, ids.shape[1]:]
        text = tokenizer.decode(new, skip_special_tokens=True).strip()
        print(f"=== {name.split('/')[1]} · run {run} · {len(new)} tokens · {seconds:.1f} s "
              f"({len(new) / seconds:.1f} tokens/s)")
        print(text, "\n", flush=True)
    del model
