# Housewise

**Say it. Your home codes it.**

Housewise is a smart home with its own AI. It lives on your hub, works offline, and plain code checks
everything it does.

You describe a device in plain words; the AI on your hub writes its config or firmware, a build-and-test loop
checks it, and after your OK it is updated over the air. A second AI runs the home day to day, but
plain code checks every action it proposes, and the home keeps running on your own network when the
internet is down.

This repo is the open part of the project: the protocol any device can speak, the firmware, and the
code from the videos.

## What is here

| Folder | What | Status |
|---|---|---|
| [`docs/vision.md`](docs/vision.md) | The idea, the principles, the roadmap | v1 |
| [`protocol/`](protocol/) | How devices talk to the hub: MQTT topics + JSON Schemas, based on W3C WoT Thing Description 1.1 | v0.1 draft |
| [`demos/`](demos/) | Code from the videos: [a small AI in ten lines](demos/f1-ten-lines/), [count a model's parameters](demos/f2-count-parameters/), [cut a sentence into tokens](demos/s1-tokens/), [the words closest to a word](demos/s2-vectors/), [turn the knobs: temperature, top-p, context](demos/f3-knobs/), [watch an AI pick its next word](demos/s3-next-word/), [a small student taught by DeepSeek-R1](demos/s8-student/) | F1, F2, F3, S1, S2, S3, S8 ready |
| [`site/`](site/) | The one-page site at [housewise.dev](https://housewise.dev) | v1 |
| [`firmware/`](firmware/) | ESP32-S3 sample device: chip temperature, LED, OTA updates that roll back by themselves | Tested on a real board, 15 Dec 2026 |
| [`firmware/uno-serial/`](firmware/uno-serial/) | Arduino Uno over USB: temperature, humidity, LED; a bridge program joins it to the home like a Wi-Fi board | Built and tested with a pretend board, 18 Dec 2026; real board next |
| `templates/` | Arduino Uno bridge, device templates | Coming in phase 1 |

## Open core

| Open (this repo, Apache-2.0) | Not open |
|---|---|
| Vision and roadmap, device protocol and schemas, device firmware, device templates, sample tests, guides, video demo code | The AI models and their training data, the hub, the cloud service |

The hosted dashboard, API and MCP server will be free to use.

## Get involved

- Read the [vision](docs/vision.md) and the [protocol](protocol/README.md); open an issue with questions or ideas.
- See [CONTRIBUTING.md](CONTRIBUTING.md). Device templates are the easiest first contribution once phase 1 lands.
- The project is built in public, with a video for each step (English and Persian, with subtitles), from the IoT Mentor channel ([iotmentor.dev](https://iotmentor.dev)).

## License

[Apache License 2.0](LICENSE).
