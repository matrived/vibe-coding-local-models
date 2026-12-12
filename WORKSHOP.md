# Workshop: Vibe Coding with Local Models

Do the [setup](SETUP.md) first. Every command below runs on the machine with Lemonade Server.

## How this workshop works

You start with a single nearly-empty `game.html`. Pre-written AI sub-agents build it from scratch in
front of you using **OpenCode** connected to **Lemonade Server** running locally on an
**AMD Ryzen AI Max 395 (Strix Halo)**.

OpenCode talks to a **router**, not to one model. Lemonade looks at every request and picks a model for it.

| What you ask for | Model | Runs on |
|---|---|---|
| `@ui-renderer` (by name) | Qwen3.5-9B | GPU |
| Small tweaks (Gemma: SMALL) | Qwen3.5-9B | GPU |
| Everything else, incl. fixes (Gemma: BIG) | Qwen3.6-35B-A3B | GPU |
| Questions about the code (challenge) | Qwen3.5-4B | NPU |

Who decides? Gemma 4 E4B, a small model on the CPU. It reads every other prompt and answers SMALL or BIG.
Lemonade could also use a dedicated decision model for this, but to begin with we keep it simple: Gemma's
rules are a plain-English prompt you can read and change.

Once the game is running, you take over and push the agents further.

### Project structure

```
space-battle-agentic-game-dev/
├── game.html                    # starts nearly empty, the agents build the game here
├── .opencode/
│   ├── config.toml
│   └── agents/
│       ├── ui-renderer.md
│       ├── physics-movement.md
│       ├── gameplay-rules.md
│       ├── vfx-polish.md
│       └── boss-ai.md
├── space-router.json            # router policy (copied in during setup)
└── trackb-space-router-npu.json # router policy with the NPU rule (copied in during setup)
```

### Architecture

```
OpenCode ──► Lemonade Server :13305 ──► user.Space-Router
                                          ├─ "@ui-renderer"            ─► Qwen3.5-9B       (GPU)
                                          ├─ Gemma 4 E4B (CPU) SMALL   ─► Qwen3.5-9B       (GPU)
                                          ├─ Gemma 4 E4B (CPU) BIG     ─► Qwen3.6-35B-A3B  (GPU)
                                          └─ short question (Track B)  ─► Qwen3.5-4B       (NPU)
```

## Step 1 - Register the router

Go to the project folder:

```bash
cd ~/space-battle-agentic-game-dev
```

Have a look at `space-router.json`. Rules are checked top to bottom and the first match wins:

```bash
cat space-router.json
```

Register it with Lemonade:

```bash
curl -s -X POST localhost:13305/api/v1/pull -H 'Content-Type: application/json' --data-binary @space-router.json
```

You should get back `"status":"success"`.

## Step 2 - Watch where each request goes

Open a second terminal tab and leave this running:

```bash
journalctl -u lemond -f -o cat | grep --line-buffered "Router collection"
```

Every request OpenCode sends shows up here as one line, with the model the router picked. The Lemonade
app (`http://localhost:13305`) shows the same thing under **Monitor → Logs** (search for `Router collection`).

## Step 3 - Launch OpenCode with the router

Back in the first tab:

```bash
OPENCODE_CONFIG_CONTENT='{"provider":{"Lemonade":{"models":{"user.Space-Router":{"limit":{"context":131072,"output":32768}}}}}}' OPENCODE_DISABLE_AUTOUPDATE=true lemonade launch opencode --model user.Space-Router
```

The bottom bar should say `user.Space-Router`. The setting in front gives OpenCode a bigger context window.

## Step 4 - Confirm agents are loaded

```
/agents
```

You should see:

```
build           (main agent)
ui-renderer
physics-movement
gameplay-rules
vfx-polish      (optional)
boss-ai         (optional)
```

Press **ESC** to start building the game.

## Build the game - invoke agents in order

> The bottom bar has to say **Build**. If it doesn't, press **Tab** until it does. Only Build mode can change files.

### Step 5 - Visual layer

Typing `@ui-renderer` at the start of the prompt hands the job to that agent:

```
@ui-renderer build the visual foundation of the game. Visuals only: canvas, star-field, ship and enemy art, HUD and the draw loop. Do not add controls, shooting, hit detection, points or game-over - the next agents add those.
```

Takes about 2 minutes. Check the second tab: every line says `Qwen3.5-9B`, because the router routed
requests for ui-rendering to the `Qwen3.5-9B` model.

Open a third terminal tab and start the game from there. You should see stars and ship art, no gameplay yet:

```bash
xdg-open ~/space-battle-agentic-game-dev/game.html
```

**Black page?** Send this to OpenCode:

```
the game page stays black. read game.html, find any variable used before it is declared (like canvas or ctx), fix it and make sure the draw loop starts
```

If a "Choose password for new keyring" box pops up, leave it empty and click **Continue** → **Continue** → **OK** → **Don't Sign In**.

### Step 6 - Physics layer

```
@physics-movement add player movement, shooting, and collision detection
```

2-3 minutes. This time the second tab says `Qwen3.6-35B-A3B`: Gemma saw new mechanics and called it BIG.

Press **F5** in the game window, or open it again from the third tab. The ship moves and shoots, but nothing keeps score yet.

### Step 7 - Gameplay layer

```
@gameplay-rules add scoring, levels, enemy spawning, lives, and game-over
```

About 5 minutes, on the big model again. After this you have a full game. Press **F5** in the game
window, or open it again from the third tab. Press **Enter** on the title screen to play.

| Key | Action |
|-----|--------|
| `WASD` / `Arrows` | Move |
| `Space` | Shoot |
| `P` | Pause |
| `R` | Restart |

## Challenge - fool the router

Gemma decides every prompt except `@ui-renderer`. SMALL goes to Qwen3.5-9B, BIG goes to Qwen3.6.

```
add a pulsing cyan ring around the ship
```

```
add a dodge-roll on Shift with a 2 second cooldown
```

Don't want to wait for a build? Ask the router directly. Paste this once in a spare terminal tab:

```bash
why() { curl -s localhost:13305/api/v1/chat/completions -H 'Content-Type: application/json' -d "$(python3 -c 'import json,sys; print(json.dumps({"model":"user.Space-Router","route_trace":True,"max_tokens":1,"messages":[{"role":"user","content":sys.argv[1]}]}))' "$1")" | python3 -c 'import json,sys; r=json.load(sys.stdin)["x_lemonade_route"]; rule=r.get("matched_rule") or "default"; g=[s for s in r.get("trace",[]) if "label" in s]; how="Gemma on CPU said "+("SMALL" if g[0].get("result") else "BIG") if g else ("keyword match ("+rule+")" if rule!="default" else "default, nothing matched"); print(r["route_to"].replace("user.",""), " <-", how)'; }
```

Then try:

```bash
why "make the bullets green"
why "add a second player"
```

It prints the model and who picked it: a keyword, or Gemma on the CPU. Try your own and see if you can fool the judge.

### When the game breaks

A black page or a frozen game means a JavaScript error. Press **F12** in the browser, open **Console**,
and give the red line to OpenCode, e.g. *the game freezes, console says ..., please fix it*. Getting the
agent to fix it is part of the challenge.

## Optional - agents 4 and 5

Two more agents come with the project. The file is much bigger by now, so give each one 8-10 minutes.

### Agent 4 - VFX Polish

Fresh session first, so the context starts empty:

```
/new
```

```
@vfx-polish add screen shake on player hit and red vignette when lives = 1. add an animated nebula drifting across the star-field. add a motion trail behind the player ship
```

### Agent 5 - Boss AI

Fresh session again, leave the VFX chat behind:

```
/new
```

```
@boss-ai add a 3-phase boss called The Void Sovereign that spawns at level 5
```

The boss only shows up at level 5. If the game goes black or freezes, use F12 as above. Which model
did each agent get? Check the second tab.

## Challenge - put the NPU to work

Code questions don't need the big GPU model. `trackb-space-router-npu.json` is the same router plus one
rule on top: short questions with "explain", "why does", "what does" or "how does" go to Qwen3.5-4B on the NPU.

```bash
cd ~/space-battle-agentic-game-dev && grep questions-to-npu trackb-space-router-npu.json
```

**1. Switch to the NPU router.** Register `trackb-space-router-npu.json`, give OpenCode a clean slate
(the NPU model has a much smaller context), then send:

```
explain how collision detection works in game.html
```

*Hint: you have done both already - registering a router (Step 1) and starting a fresh session (`/new`).*

**2. Prove it ran on the NPU.** The answer takes about a minute. How can you tell it came from the NPU
and not the GPU?

*Hint: the second tab shows which model answered. For the device, open
`http://localhost:13305/api/v1/health` in the browser.*

Keep questions under 300 characters, longer ones go to the GPU.

## Tip - viewing routing decisions

Want to see how your whole session was routed? Run this in a new terminal tab, any time, as often as you like:

```bash
python3 ~/vibe-coding-local-models/scripts/routing-report.py report
```

For every prompt you typed in OpenCode you get the time, how many requests went to each model, and
whether a keyword or Gemma on the CPU decided. It takes 1-2 minutes.

## Troubleshooting

**Arrow keys not working** - click the canvas to give it focus, or ask:

```
@physics-movement arrow keys not working - fix keyboard focus on the canvas
```

**Wrong model in OpenCode's bottom bar** - quit with `/exit` and launch it again (Step 3).

**Black page or frozen game** - press **F12** in the browser, open **Console**, and paste the red error into OpenCode.

**Keyring password popup** - leave both fields blank and click **Continue**. No password is needed.

**Agent broke the game** - go back to the last version you committed:

```bash
git checkout game.html
```

Commit after each working feature:

```bash
git add game.html && git commit -m "feat: what you added"
```
