# Count a model's parameters

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/f2-count-parameters/f2-count-parameters.ipynb) Run it in your browser, nothing to install.

The demo from Foundations video F2, "What 0.6 billion parameters really means". It loads
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B), cuts a sentence into tokens, counts every parameter, and works
out how much memory the model needs at 16, 8 and 4 bits.

## Run it

Needs Python 3.10 or newer. No graphics card needed. Same setup as [F1](../f1-ten-lines):

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install "transformers[torch]"
python count.py
```

The first run downloads the model: about 1.5 GB. Your own sentence, in any language:

```
python -X utf8 count.py "Turn on the garden water."
```

(`-X utf8` lets the Windows console show other alphabets.)

## What we got (8 Dec 2026, Transformers 5.20.2, torch 2.14.1, CPU)

```
6 tokens: ['Turn', ' off', ' the', ' porch', ' light', '.']
All parameters: 596,049,920
Word table:     155,582,464
The 28 layers:  440,467,456
16-bit: 1.19 GB
 8-bit: 0.60 GB
 4-bit: 0.30 GB
```

## The one sum

Billions of parameters × bytes per number = gigabytes (2 bytes at 16 bits, 1 at 8, 0.5 at 4). Add some room for the
conversation and the program.

The download is 1.5 GB, not 1.2: the file stores the word table twice (`embed_tokens` and `lm_head`, identical),
while the model, once loaded, uses one copy for both jobs (`tie_word_embeddings` in
[config.json](https://huggingface.co/Qwen/Qwen3-0.6B/blob/main/config.json)).
