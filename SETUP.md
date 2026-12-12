# Setup

Hardware: AMD Ryzen AI Max 395 (Strix Halo) with the NPU driver installed, Ubuntu 24.04.
The workshop runs four models at once (about 36 GB), so use a machine with plenty of unified memory.

## 1. Lemonade Server

```bash
sudo add-apt-repository -y ppa:lemonade-team/bleeding-edge
sudo apt-get update
sudo apt-get install -y lemonade-server
lemonade --version        # 2026.52.0 or newer
```

The stable PPA (`ppa:lemonade-team/stable`) works too. Versions before 2026.52 route correctly, but the
Lemonade app hides a router once it has been loaded and opens it in an empty editor.

Keep four models loaded at the same time:

```bash
lemonade config set max_loaded_models=4
```

## 2. Models

The coding models and the judge run with "thinking" turned off, so they answer straight away.

```bash
# Qwen3.6-35B-A3B: the big coding model (GPU)
lemonade pull user.Qwen3.6-35B-A3B-NoThinking \
  --checkpoint main unsloth/Qwen3.6-35B-A3B-GGUF:Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf \
  --checkpoint mmproj unsloth/Qwen3.6-35B-A3B-GGUF:mmproj-F16.gguf \
  --recipe llamacpp --label tool-calling --label vision

# Qwen3.5-9B: the small coding model (GPU)
lemonade pull user.Qwen3.5-9B-NoThinking \
  --checkpoint main unsloth/Qwen3.5-9B-GGUF:Qwen3.5-9B-UD-Q4_K_XL.gguf \
  --checkpoint mmproj unsloth/Qwen3.5-9B-GGUF:mmproj-F16.gguf \
  --recipe llamacpp --label tool-calling --label vision

# Gemma 4 E4B: the judge (CPU)
lemonade pull user.Gemma4-E4B-QAT-GGUF-NoThinking \
  --checkpoint main unsloth/gemma-4-E4B-it-GGUF:Q4_K_M \
  --recipe llamacpp
```

The workshop was built with a QAT (quantization-aware trained) GGUF of Gemma 4 E4B. Any Gemma 4 E4B
instruct GGUF works as the judge; swap the `--checkpoint main` line for the build you prefer.

NPU model for the challenge:

```bash
lemonade backends install flm:npu
lemonade pull qwen3.5-4b-FLM
```

## 3. Load each model once and save its options

```bash
lemonade load user.Qwen3.6-35B-A3B-NoThinking --ctx-size 65536 --llamacpp vulkan \
  --llamacpp-args '--chat-template-kwargs {"enable_thinking":false}' --save-options
lemonade load user.Qwen3.5-9B-NoThinking --ctx-size 65536 \
  --llamacpp-args '--chat-template-kwargs {"enable_thinking":false}' --save-options
lemonade load user.Gemma4-E4B-QAT-GGUF-NoThinking --llamacpp cpu --ctx-size 4096 \
  --llamacpp-args '--chat-template-kwargs {"enable_thinking":false}' --save-options
lemonade load qwen3.5-4b-FLM
```

The first load of each engine downloads it. Check that all four are up, on the right devices
(expect `gpu`, `gpu`, `cpu`, `npu`):

```bash
curl -s localhost:13305/api/v1/health | python3 -c "import json,sys; [print(m['model_name'], m.get('device')) for m in json.load(sys.stdin)['all_models_loaded']]"
```

## 4. OpenCode

Install [OpenCode](https://opencode.ai). The workshop was run with OpenCode 1.19.6. Lemonade starts it
for you with `lemonade launch opencode` (see the workshop, Step 3).

## 5. Project and router files

```bash
git clone https://github.com/matrived/space-battle-agentic-game-dev ~/space-battle-agentic-game-dev
git clone https://github.com/matrived/vibe-coding-local-models ~/vibe-coding-local-models
cp ~/vibe-coding-local-models/router/*.json ~/space-battle-agentic-game-dev/
```

That's it. Continue with [WORKSHOP_STORY.md](WORKSHOP_STORY.md).
