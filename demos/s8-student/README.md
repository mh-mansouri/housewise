# A small student taught by DeepSeek-R1, next to a plain model

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/s8-student/s8-student.ipynb) Run it in your browser, nothing to install.

The demo from Supplementary video S8, "How DeepSeek does more with less". It asks two models of the same size the same
home question and prints each answer, how many tokens it wrote and how long it took:

- [DeepSeek-R1-Distill-Qwen-1.5B](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B): the "student", a
  Qwen2.5 1.5B model fine-tuned on 800k examples written by DeepSeek-R1. It thinks out loud first (between `<think>` and
  `</think>`), then answers.
- [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct): a plain chat model with 1.5B parameters.

## Run it

Needs Python 3.10 or newer. No graphics card: it runs on the CPU.

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install torch transformers
python -X utf8 student.py
```

The first run downloads both models: about 3.5 GB and 3 GB. The student's thinking takes a few minutes on a laptop CPU.
Your own question, in any language:

```
python -X utf8 student.py "The room is 28 °C. Should I turn on the fan or the heater? Answer in one word."
python -X utf8 student.py --runs 3      # 3 runs each, to get a fair speed number
```

Sampling is set as DeepSeek advises for its R1 models (temperature 0.6, top-p 0.95), with a fixed seed per run, so a run
repeats on the same machine. Another machine or PyTorch build can give other answers.

## What we got (25 Dec 2026, Transformers 5.20.2, torch 2.14.1 CPU, Python 3.10, laptop: Intel CPU, 4 threads)

The question: "The room is 28 °C. Should I turn on the fan or the heater? Answer in one word." Time = the middle of 3
runs, with the lowest and highest in brackets.

| Model | Answer, runs 1 · 2 · 3 | Tokens | Seconds |
|---|---|---|---|
| DeepSeek-R1-Distill-Qwen-1.5B | fan · heater · fan | 649 · 665 · 993 | 225.6 (220.9–328.5) |
| Qwen2.5-1.5B-Instruct | "Turn on the fan." (all 3) | 6 each | 2.4 (2.4–2.5) |

On this everyday question the student thought for almost four minutes and was right two times out of three. The plain
model was right every time, in two and a half seconds. Asked in Persian, both got it wrong: at 1.5B, Persian is still
hard for them.

The student shines where it was taught: on AIME 2024 competition math it scored 28.9% on the first try, GPT-4o 9.3%, in
DeepSeek's own table ([DeepSeek-R1 README](https://github.com/deepseek-ai/DeepSeek-R1), "Distilled Model Evaluation").
Test a model on your own questions before you trust it.

## How it works

1. Each model gets the question as one chat message, through its own chat template (no system message: DeepSeek's
   advice for R1 models).
2. `generate` writes up to 1,024 new tokens, picking each one by chance among the likeliest (temperature 0.6, top-p 0.95).
3. The script counts the new tokens and the seconds, then frees the first model before it loads the second.

A model's answer is a suggestion. That's why in Housewise plain code checks every action: a risky one (heat, locks,
doors, mains) waits for the user's yes.

Licences: DeepSeek-R1-Distill-Qwen-1.5B is MIT (from Qwen2.5, Apache 2.0); Qwen2.5-1.5B-Instruct is Apache 2.0.
