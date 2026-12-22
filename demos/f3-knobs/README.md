# Turn the knobs: temperature, top-p, context

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/f3-knobs/f3-knobs.ipynb) Run it in your browser, nothing to install.

The demo from Foundations video F3, "The knobs: temperature, top-p, context". It asks
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) one question and shows:

1. the model's chances for its first token at temperature 0.5, 1 and 2, and how many tokens top-p 0.9 keeps;
2. three answers at temperature 0 (always the top token), 0.7 and 1.5;
3. how much memory the context needs: per token, and for a full room of 32,768 tokens.

## Run it

Needs Python 3.10 or newer. No graphics card needed. Same setup as [F1](../f1-ten-lines) and [F2](../f2-count-parameters):

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install "transformers[torch]"
python knobs.py
```

The first run downloads the model: about 1.5 GB. Your own question, in any language:

```
python -X utf8 knobs.py "Give my kitchen lamp a funny name. Reply with the name only."
```

(`-X utf8` lets the Windows console show other alphabets.) The dice are fixed with `torch.manual_seed`, so every run
gives the same answers; change the seeds for new ones.

## What we got (11 Dec 2026, Transformers 5.20.2, torch 2.14.1, CPU)

```
temperature 0.5: 'Light' 37%, 'Wh' 17%, 'P' 17%, 'light' 13%, 'Sure' 6% | top-p 0.9 keeps 5 tokens
temperature 1.0: 'Light' 15%, 'Wh' 10%, 'P' 10%, 'light' 9%, 'Sure' 6% | top-p 0.9 keeps 89 tokens
temperature 2.0: 'Light' 2%, 'Wh' 1%, 'P' 1%, 'light' 1%, 'Sure' 1% | top-p 0.9 keeps 10770 tokens
temperature 0:   ['Lighting the porch!', 'Lighting the porch!', 'Lighting the porch!']
temperature 0.7: ['Porchlight', 'Sunlight South', 'Light at the porch!']
temperature 1.5: ['PorchIp憩！', 'Sunset South', 'Petitionalach Chamber reacts promptly and Fury Despite Failure']
Room per token: 114,688 bytes
Full room, 32,768 tokens: 3.76 GB
```

## The numbers behind it

- **Temperature** divides the model's scores before they become chances: below 1 the favourite gets stronger, above 1
  the chances even out. Temperature 0 means no dice at all (`do_sample=False`).
- **Top-p** keeps the top tokens until their chances add up to p, and drops the rest.
- Qwen's own settings: temperature 0.6, top-p 0.95, top-k 20 in
  [generation_config.json](https://huggingface.co/Qwen/Qwen3-0.6B/blob/main/generation_config.json); for quick answers
  (thinking off) the [model card](https://huggingface.co/Qwen/Qwen3-0.6B) suggests 0.7 and 0.8, and warns against
  temperature 0 when the model thinks step by step.
- **Context**: for every token it keeps, each of the 28 layers stores keys and values: 2 × 28 layers × 8 heads × 128
  numbers × 2 bytes = 114,688 bytes ([config.json](https://huggingface.co/Qwen/Qwen3-0.6B/blob/main/config.json)).
  A full room of 32,768 tokens is 3.76 GB, more than three times the model's own 1.19 GB.
