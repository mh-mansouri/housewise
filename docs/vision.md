# Vision

## The problem

Smart homes are still set up by hand: pick a device, find the right firmware or integration, wire it
into a hub, write the rules. And many depend on a cloud service, so they stop working when the
internet does.

## The idea

Two AI models, installed on your hub and tuned for the job: one turns your words into device code, one runs the home. Plain code checks everything they do.

| Part | Job | Where it runs |
|---|---|---|
| **Device Programmer** | Plain words in, device config or firmware out, plus the device's description (which sets how it talks to the hub); then an over-the-air update after your OK | On the hub; the cloud only as an optional helper for big jobs |
| **Home Manager** | Runs the devices and service points, moves data inside the home and over the internet | On the hub, offline |
| **Hub** (service point) | Device list, rules, updates, an offline queue; checks every action | A Raspberry Pi on your network |

```mermaid
flowchart LR
  subgraph Home["Your home network"]
    D1[ESP32 devices] -- MQTT --> SP1[Service point: broker + hub + both AI models]
    U[Arduino Uno] -- USB serial --> SP1
    SP2[Second service point: broker + hub] <-- MQTT bridge --> SP1
  end
  SP1 -- "outgoing only, when online" --> C[Cloud: dashboard, API, MCP, optional AI help]
```

## Principles

| Principle | What it means |
|---|---|
| The AI lives at home | It runs on your hub and needs no internet. If it ever stops, rules, the dashboard and device control keep running as plain code |
| The AI is never in the live control loop | The AI proposes; code checks the action against the device's description; code acts |
| Risky actions ask you | Heat, locks, doors and anything on mains need a person's yes, every time |
| No firmware without your OK | The Device Programmer builds and tests; you approve each update |
| Low voltage for DIY | Home-made builds use USB or up to 12 V; mains loads only through certified smart plugs |
| An open protocol | Any device that speaks the [protocol](../protocol/README.md) can join, whoever built it |
| Your data stays home | Data stays on the hub by default; the cloud keeps the minimum |
| Small models, measured | Each AI change runs its test set before and after, and ships only if it is better and passes every safety case |

## Roadmap

```mermaid
flowchart LR
  P0[P0 Setup] --> P1[P1 Working home, no AI] --> P2[P2 Device Programmer] --> P3[P3 Home Manager, offline] --> P4[P4 Fine-tuning] --> P5[P5 Free public product] --> P6[P6 Community]
```

| Phase | About | Done when |
|---|---|---|
| P0 Setup | Week 1 | This repo is live with the vision and protocol v0.1 |
| P1 Working home, no AI | Weeks 2–5 | A Pi service point, three ESP32 devices (temperature, low-voltage light, door sensor) and an Uno work from a local dashboard, with simple rules and over-the-air updates |
| P2 Device Programmer | Weeks 6–9 | A device described in plain words gets working config or firmware from the AI on your hub, tested in a simulator, then updated after your OK |
| P3 Home Manager | Weeks 10–13 | Typed commands on the Pi become checked actions, unplugged from the internet; a second service point joins |
| P4 Fine-tuning | Weeks 14–19 | Small models tuned for the job beat the baseline; plus one sensor with a tiny on-chip model |
| P5 Free public product | Weeks 20–25 | A new user connects a Pi, adds a device, and controls it from the dashboard and from an AI assistant through MCP |
| P6 Community | Week 26 on | The first outside pull request is merged; device templates; a Home Assistant bridge |
| Later: adaptive AI | After P4 | The AI on your hub keeps learning from your home, and every update still passes its tests |

Weeks are estimates for a part-time project.

## How to follow and help

Each phase gets a video (English and Persian, with subtitles). Questions and ideas: open an issue.
See [CONTRIBUTING.md](../CONTRIBUTING.md).
