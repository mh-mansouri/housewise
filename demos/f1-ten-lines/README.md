# A small AI in ten lines

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/f1-ten-lines/f1-ten-lines.ipynb) Run it in your browser, nothing to install.

The demo from Foundations video F1, "Why Python and C++". It asks a small AI model one question:

> Turn off the porch light. Answer only in JSON: device, action.

The model is [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B): 0.6 billion parameters, Apache-2.0 license.

## 1. Python, with Hugging Face Transformers

Needs Python 3.10 or newer. No graphics card needed.

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install "transformers[torch]"
python ten_lines.py
```

The first run downloads the model: about 1.5 GB ([file list](https://huggingface.co/Qwen/Qwen3-0.6B/tree/main)).

## 2. The same model in llama.cpp (C++), from a 4-bit file

1. Download llama.cpp for your computer from its [releases page](https://github.com/ggml-org/llama.cpp/releases)
   (Windows without a graphics card: the `bin-win-cpu-x64` zip) and unzip it.
2. In that folder, run:

```
llama-cli -hf ggml-org/Qwen3-0.6B-GGUF:Q4_0 -p "Turn off the porch light. Answer only in JSON: device, action." -st --reasoning off
```

The first run downloads the 4-bit file: about 430 MB
([file list](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/tree/main)).

| Flag | Does |
|---|---|
| `-hf` | Gets the model from Hugging Face |
| `-p` | The question |
| `-st` | Answers once, then exits |
| `--reasoning off` | Skips Qwen3's "thinking" step, like `enable_thinking=False` in the Python file |

## Why "thinking off"

Qwen3 can think out loud before it answers. That is slower, and for a one-line command we want
just the JSON.
