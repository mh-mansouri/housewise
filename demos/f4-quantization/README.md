# Make a model small: quantization, tested

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/f4-quantization/f4-quantization.ipynb) Run it in your browser, nothing to install.

The demo from Foundations video F4, "Making a model small: quantization". It takes
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) and shows:

1. what rounding to 8 and 4 bits does to the model's real weights (`round_weights.py`);
2. how to make 8-, 4- and 2-bit files yourself with llama.cpp, and how fast each one is;
3. whether the answers are still right: ten home commands per file, scored (`home_test.py`).

## 1. Round the weights

Same setup as [F1](../f1-ten-lines), [F2](../f2-count-parameters) and [F3](../f3-knobs):

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install "transformers[torch]"
python round_weights.py
```

It uses the same math as llama.cpp's `Q8_0` and `Q4_0`: blocks of 32 weights, each block with its own 16-bit scale
([ggml-quants.c](https://github.com/ggml-org/llama.cpp/blob/master/ggml/src/ggml-quants.c),
`quantize_row_q8_0_ref` and `quantize_row_q4_0_ref`).

## 2. Make the small files

Get llama.cpp as in [F1](../f1-ten-lines) (the `bin-win-cpu-x64` zip on Windows) and the 16-bit file
`Qwen3-0.6B-f16.gguf` (1.5 GB) from [ggml-org/Qwen3-0.6B-GGUF](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/tree/main).
In the llama.cpp folder:

```
llama-quantize Qwen3-0.6B-f16.gguf qwen3-0.6b-q8_0.gguf Q8_0
llama-quantize Qwen3-0.6B-f16.gguf qwen3-0.6b-q4_0.gguf Q4_0
llama-quantize Qwen3-0.6B-f16.gguf qwen3-0.6b-q2_k.gguf Q2_K
llama-bench -m Qwen3-0.6B-f16.gguf -m qwen3-0.6b-q8_0.gguf -m qwen3-0.6b-q4_0.gguf -m qwen3-0.6b-q2_k.gguf -p 0 -n 64 -r 3
```

`llama-bench` prints each file's size and how many tokens a second it writes (`tg64`).

## 3. Test the answers

```
python -X utf8 home_test.py <llama.cpp folder> Qwen3-0.6B-f16.gguf qwen3-0.6b-q8_0.gguf qwen3-0.6b-q4_0.gguf qwen3-0.6b-q2_k.gguf
```

Each command gets ` Answer only in JSON: {"device": "...", "action": "on" or "off"}`; an answer is right when the
device names the right room and the action is right. Temperature 0, so every run gives the same answers.
`--40` runs 40 plainer commands instead; `--fa` runs ten Persian ones. Put your own commands in the lists at the top.

## What we got (11 Dec 2026, Intel Core i7-1165G7, CPU only, llama.cpp b13047, Transformers 5.20.2)

```
16-bit: +0.0210 -0.0270 +0.0488 -0.0459 -0.0518 +0.0107
 8-bit: +0.0210 -0.0272 +0.0489 -0.0458 -0.0520 +0.0105
 4-bit: +0.0197 -0.0295 +0.0491 -0.0491 -0.0491 +0.0098
440,401,920 weights; on average off by 0.6% (8-bit), 9.2% (4-bit)
```

| File | Size | Tokens a second (llama-bench) | 10 commands | 40 plain commands | 10 Persian commands |
|---|---|---|---|---|---|
| 16-bit (`f16`) | 1,509 MB | 17 | 6 | 33 | 1 |
| 8-bit (`Q8_0`) | 805 MB | 24 | 5 | 33 | 0 |
| 4-bit (`Q4_0`) | 469 MB | 42 | 9 | 35 | 0 |
| 2-bit (`Q2_K`) | 347 MB | 33 | 0 | 0 | 0 |

16, 8 and 4 bits score about the same (ten commands are too few to rank them); at 2 bits the model writes nonsense.
The Persian score is low at every size: this small model's Persian is weak.

## Why the files aren't exactly a half and a quarter

- The 16-bit file keeps the word table twice (`token_embd` and `output`, 151,936 × 1,024 each), so it is 1.5 GB, not 1.2.
- Every block of 32 weights also keeps its scale: `Q8_0` is 8.5 bits per weight, `Q4_0` 4.5.
- `llama-quantize` keeps a few parts at more bits: with `Q4_0` the last layer (`output`) is 6-bit (`Q6_K`); with
  `Q2_K` some layers are 3-bit and the last one 6-bit, 3.6 bits per weight on average.
