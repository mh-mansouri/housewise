# Find the words closest to a word

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mh-mansouri/housewise/blob/main/demos/s2-vectors/s2-vectors.ipynb) Run it in your browser, nothing to install.

The demo from Supplementary video S2, "Token vectors: words as lists of numbers". It loads
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B), takes its word table (one row of 1,024 numbers for each of its
151,936 token slots), and finds the rows that point most like the row of the word you give it.

## Run it

Needs Python 3.10 or newer. No graphics card: it runs on the CPU.

```
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install torch transformers
python -X utf8 vectors.py
```

The first run downloads the model: about 1.5 GB. Your own words, in any language:

```
python -X utf8 vectors.py lamp kitchen cold در چراغ
```

A space is put in front of each word, as in the middle of a sentence. A word that the tokenizer cuts into pieces has
no row of its own, and the script says so. (`-X utf8` lets the Windows console show other alphabets.)

## What we got (10 Dec 2026, Transformers 5.20.2, torch 2.14.1 CPU, Python 3.10)

```
lamp: token 27962, a row of 1024 numbers: [0.002, -0.068, 0.04, 0.052] ...
   0.75   lamps
   0.74   Lamp
   0.65  lamp
   0.57  灯
   0.53  燈
   0.48  灯具
   0.41  灯光
   0.41   lantern
kitchen: token 9780, a row of 1024 numbers: [0.006, -0.06, 0.045, 0.053] ...
   0.73   Kitchen
   0.71  厨房
   0.71   kitchens
   0.67  Kitchen
   0.51  キッチン
   0.51  廚
   0.50   cocina
   0.48   culinary
cold: token 9255, a row of 1024 numbers: [0.02, -0.064, 0.019, 0.028] ...
   0.82  cold
   0.78   Cold
   0.78  Cold
   0.71  冷
   0.62   colder
   0.58   холод
   0.54   chilly
   0.53  寒冷
در: token 76841, a row of 1024 numbers: [-0.025, -0.014, 0.004, 0.021] ...
   0.40  در
   0.29   بر
   0.29   با
   0.26   الدر
   0.26   في
   0.25  درس
   0.24   است
   0.23   و
چراغ: 4 pieces [' ', 'چ', 'ر', 'اغ'], no row of its own
```

## What the score means

Each row is compared by its direction, not its size: both rows are scaled to length 1 and multiplied, number by number
([cosine similarity](https://scikit-learn.org/stable/modules/metrics.html#cosine-similarity)). 1 means the same
direction; about 0 means nothing in common. Rows start random and are nudged during training, so words used in the same
places end up pointing the same way: "lamp" next to the Chinese 灯, "kitchen" next to 厨房 and cocina, and "cold" close
to "warm" (0.48) and "hot" (0.46) too, because opposites appear in the same places.

## And Persian

Only 12 of the 151,643 tokens hold a letter used only in Persian (پ چ ژ گ ک ی), and the longest of them is two letters.
So a Persian word with one of these letters never has a row of its own: «چراغ» is four pieces. «در», one of the few
Persian words with a row, sits among «بر»، «با»، «است» and the Arabic «في» ("in"): for this model it means "in", not
"door" (door ~ «در»: 0.09).
