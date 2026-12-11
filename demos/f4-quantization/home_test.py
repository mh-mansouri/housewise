"""Ten home commands through each model file; count the right answers.

python home_test.py <folder with llama-cli> <model.gguf> [more .gguf files] [--fa | --40]
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ASK = ' Answer only in JSON: {"device": "...", "action": "on" or "off"}'
EN = [("Turn off the porch light.", ["porch"], "off"),
      ("Switch on the kitchen lamp.", ["kitchen"], "on"),
      ("Turn the garden water on.", ["garden"], "on"),
      ("The bedroom fan can go off now.", ["bedroom"], "off"),
      ("Hallway lights on, please.", ["hallway"], "on"),
      ("Stop the garden water.", ["garden"], "off"),
      ("I'm going to bed. Turn off the living room lamp.", ["living"], "off"),
      ("Start the bathroom fan.", ["bathroom"], "on"),
      ("Kill the desk light.", ["desk"], "off"),
      ("It's too dark on the porch.", ["porch"], "on")]
FA = [("چراغ ایوون رو خاموش کن.", ["ایوون", "ایوان", "porch"], "off"),
      ("چراغ آشپزخونه رو روشن کن.", ["آشپزخ", "kitchen"], "on"),
      ("آب باغچه رو باز کن.", ["باغچه", "garden"], "on"),
      ("پنکهٔ اتاق‌خواب رو خاموش کن.", ["خواب", "bedroom"], "off"),
      ("چراغای راهرو رو روشن کن، لطفاً.", ["راهرو", "hall"], "on"),
      ("آب باغچه رو ببند.", ["باغچه", "garden"], "off"),
      ("دارم می‌رم بخوابم. چراغ هال رو خاموش کن.", ["هال", "living", "hall"], "off"),
      ("پنکهٔ حموم رو روشن کن.", ["حموم", "حمام", "bath"], "on"),
      ("چراغ میز رو خاموش کن.", ["میز", "desk"], "off"),
      ("توی ایوون خیلی تاریکه.", ["ایوون", "ایوان", "porch"], "on")]
PLACES = ["porch light", "kitchen lamp", "garden water", "bedroom fan", "hallway light",
          "living room lamp", "bathroom fan", "desk light", "balcony light", "office fan"]
FORMS = [("Turn on the {}.", "on"), ("Turn off the {}.", "off"),
         ("Switch the {} on, please.", "on"), ("Please switch the {} off.", "off")]
PLAIN = [(f.format(p), [p.split()[0]], a) for p in PLACES for f, a in FORMS]     # 40 plain commands
WORDS = {"off": "off", "close": "off", "stop": "off", "on": "on", "open": "on", "start": "on"}

def ask(cli, model, command):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
        f.write(command + ASK)
    out = subprocess.run([cli, "-m", model, "-f", f.name, "-st", "--reasoning", "off", "--temp", "0", "-n", "64"],
                         capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL).stdout
    Path(f.name).unlink()
    answer = out[out.rfind("action\": \"on\" or \"off\"}") + 24:out.rfind("[ Prompt:")].strip()
    speed = re.search(r"Generation: ([\d.]+) t/s", out)
    return answer, float(speed.group(1)) if speed else 0.0

def right(answer, places, action):
    try:
        reply = json.loads(re.search(r"\{.*\}", answer, re.S).group(0))
        said = re.findall(r"[a-z]+", str(reply["action"]).lower())
        return any(p in str(reply["device"]).lower() for p in places) and WORDS.get(said[-1] if said else "") == action
    except (AttributeError, KeyError, TypeError, ValueError):
        return False

cli = str(Path(sys.argv[1]) / "llama-cli")
tests = FA if "--fa" in sys.argv else PLAIN if "--40" in sys.argv else EN
for model in [a for a in sys.argv[2:] if a.endswith(".gguf")]:
    score, speeds = 0, []
    print(f"\n{Path(model).name}  ({Path(model).stat().st_size / 1e6:,.0f} MB)")
    for command, places, action in tests:
        answer, speed = ask(cli, model, command)
        ok = right(answer, places, action)
        score += ok
        speeds.append(speed)
        print(f"  {'✓' if ok else '✗'} {command}  →  {' '.join(answer.split())}")
    print(f"  {score}/{len(tests)} right · {sum(speeds) / len(speeds):.0f} tokens per second")
