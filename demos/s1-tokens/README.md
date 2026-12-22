# Cut a sentence into tokens

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/s1-tokens/s1-tokens.ipynb) Run it in your browser, nothing to install.

The demo from Supplementary video S1, "Tokens: how a model cuts up your sentence". It loads only the tokenizer of
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) and shows how a sentence becomes tokens: the pieces, and the
number of each piece.

## Run it

Needs Python 3.10 or newer. No graphics card, and no torch: only the tokenizer is loaded.

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install transformers
python -X utf8 tokens.py
```

The first run downloads the tokenizer: about 16 MB (not the 1.5 GB model). Your own sentences, in any language:

```
python -X utf8 tokens.py "Turn on the garden water." "آب باغچه رو باز کن."
```

(`-X utf8` lets the Windows console show other alphabets.)

## What we got (10 Dec 2026, Transformers 5.20.2, Python 3.10)

```
6 tokens: Turn off the porch light.
  pieces:  ['Turn', ' off', ' the', ' porch', ' light', '.']
  numbers: [19389, 1007, 279, 44647, 3100, 13]
9 tokens: Släck lampan på verandan.
  pieces:  ['Sl', 'ä', 'ck', ' lam', 'pan', ' på', ' ver', 'andan', '.']
  numbers: [7442, 2305, 377, 31603, 848, 9114, 2739, 82808, 13]
14 tokens: چراغ ایوون رو خاموش کن.
  pieces:  ['چ', 'ر', 'اغ', ' ا', 'ی', 'و', 'ون', ' رو', ' خ', 'ام', 'وش', ' ک', 'ن', '.']
  numbers: [144751, 11071, 126789, 12961, 14391, 12653, 123890, 131384, 74315, 49388, 130136, 45593, 11798, 13]
Tokens in the list: 151,643
```

The same request: 6 tokens in English, 9 in Swedish, 14 in Persian.

## Why the numbers mean something

The list starts with the 256 possible bytes. Then the pair of neighbours seen most often in a large amount of text is
joined into a new token, again and again: 151,387 times, so 256 + 151,387 = 151,643 tokens
([byte pair encoding](https://huggingface.co/learn/llm-course/chapter6/5)). A token's number is 256 + its place in
that join list, so a small number was joined early, because it was common: `" the"` is 279, the Persian letter «چ» is
144,751, near the end. Common text gets whole tokens; rare text stays in pieces.

A few more from the same tokenizer:

| Text | Tokens |
|---|---|
| `light`, `" light"`, `Light`, `" Light"`, `LIGHT` | 5 different tokens |
| `2026` | 4 (digits go one by one) |
| `۱۴۰۵` (Persian digits) | 8 (each digit is 2 bytes, never joined) |
| `😀` | 1 |
