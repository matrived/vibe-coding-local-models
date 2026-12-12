# Vibe Coding with Local Models

A hands-on workshop: AI agents in OpenCode build a browser space shooter from an empty file, fully
local on an AMD Ryzen AI Max 395 (Strix Halo). Lemonade Server routes every request to the right model
on the right engine:

| Engine | Model | Job |
|---|---|---|
| CPU | Gemma 4 E4B | judges each prompt: small tweak or big change |
| GPU | Qwen3.5-9B | UI work and small tweaks |
| GPU | Qwen3.6-35B-A3B | new mechanics, fixes, everything big |
| NPU | Qwen3.5-4B | answers short questions about the code (challenge) |

## Contents

| | |
|---|---|
| [SETUP.md](SETUP.md) | Prepare the machine: Lemonade, models, router files, OpenCode |
| [WORKSHOP_STORY.md](WORKSHOP_STORY.md) | The workshop, step by step |
| [router/space-router.json](router/space-router.json) | Router policy: keyword rule + Gemma judge |
| [router/trackb-space-router-npu.json](router/trackb-space-router-npu.json) | Same policy plus the NPU question rule |
| [scripts/routing-report.py](scripts/routing-report.py) | Per-prompt report: which model answered, and whether a keyword or Gemma decided |

## How the router decides

Rules are checked top to bottom on the last user message; the first match wins.

1. `questions-to-npu` (NPU policy only): short questions with "explain", "why does", "what does" or "how does" go to Qwen3.5-4B on the NPU.
2. `ui-to-qwen9b`: messages containing `ui-renderer` or `visuals only` go to Qwen3.5-9B.
3. `judge-small-to-qwen9b`: Gemma on the CPU labels the message SMALL or BIG; SMALL goes to Qwen3.5-9B.
4. Everything else goes to the default, Qwen3.6-35B-A3B.

### Why Gemma 4 as the judge

Lemonade can also use a small decision model for this step (a `systemone` or `zero_shot` classifier
with models such as Julia-1, Laya, or a d3 model on the NPU). They are smaller and faster and return a
confidence score. To keep things simple we start with Gemma 4: the SMALL/BIG rules are a plain-English
prompt you can read and change, and the routing trace shows Gemma's one-line reason for each decision.
Swapping in a decision model later is a change to one classifier in the policy file.

See the Lemonade [router policy guide](https://lemonade-server.ai/docs/dev/router-policy/) for the full syntax.
