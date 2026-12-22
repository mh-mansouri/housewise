# Watch an AI pick its next word

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/s3-next-word/s3-next-word.ipynb) Run it in your browser, nothing to install.

The demo from Supplementary video S3, "How the model picks the next word". It asks
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) a question and shows, for every token of the answer, the five best
tokens with their scores and chances, until the "I'm done" token wins.

## Run it

Needs Python 3.10 or newer. No graphics card: it runs on the CPU.

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install torch transformers
python -X utf8 next_word.py
```

The first run downloads the model: about 1.5 GB. Your own question, in any language (two choices and "one word only" work
best):

```
python -X utf8 next_word.py "It's hot and I want the room cooler. Should I turn on the fan or the heater? One word only."
```

## What we got (19 Dec 2026, Transformers 5.20.2, torch 2.14.1 CPU, Python 3.10)

```
pick 1: 'He' 46% (score 23.8), 'Fan' 25% (score 23.1), 'he' 13% (score 22.5), 'fan' 7% (score 21.9), 'HE' 2% (score 20.4)
pick 2: 'ater' 99% (score 25.9), 'ating' 0% (score 20.2), 'aters' 0% (score 19.2), 'ATER' 0% (score 18.1), 'aler' 0% (score 16.9)
pick 3: '<|im_end|>' 100% (score 32.2), '.' 0% (score 21.5), ' �' 0% (score 19.6), ' �' 0% (score 19.5), '</think>' 0% (score 19.0)
answer: Heater
```

The question said it's hot, and the model said heater. With "I want the room cooler" added, "fan" gets 65%. With "I want
to cool down" instead, it answers "cool".

## How it works

1. The question goes through the model's 28 layers. Out comes one row of 1,024 numbers.
2. That row is compared with every row of the word table (151,936 rows): one score each.
3. Softmax turns the scores into chances that add up to 100%. One point more makes a token about 2.7 times as likely.
4. The script takes the top token (no dice), adds it to the text and starts again.

A chance says how well a token fits the text so far. It doesn't say the answer is right. That's why in Housewise a model
only suggests, and plain code checks every action: a risky one (heat, locks, doors, mains) waits for the user's yes.
