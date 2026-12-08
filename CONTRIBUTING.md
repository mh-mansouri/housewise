# Contributing

Thanks for your interest. The project is young, so the most useful things right now are questions,
ideas and feedback on the [protocol](protocol/README.md).

## Ways to help

| What | How |
|---|---|
| A question, an idea, a bug | Open an issue |
| Feedback on the protocol | Open an issue that names the topic or schema |
| A device template (from phase 1) | A pull request with the wiring and the device description |
| A fix | A small pull request with one change |

## Before a pull request

- [ ] `python protocol/tools/validate.py` passes (if you touched `protocol/`)
- [ ] Any example device uses made-up names, with no real addresses, Wi-Fi names, passwords or keys
- [ ] Any build you describe uses low voltage only (USB or up to 12 V). Mains loads go only through certified smart plugs; this repo has no mains wiring guides
- [ ] Claims and numbers link to a source

## License of contributions

This repo is under the [Apache License 2.0](LICENSE). Unless you say otherwise, anything you submit
is under the same license (section 5 of the license).
