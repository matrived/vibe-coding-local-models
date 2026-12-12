#!/usr/bin/env python3
# m.py sample            -> background sampler (GPU busy, NPU runtime state, CPU time per model process)
# m.py dev               -> loaded models + device
# m.py boot              -> boot / preload timing
# m.py report [since]    -> per-prompt phases: time, routed requests per model, keyword vs Gemma, HW usage
import glob, json, os, sqlite3, subprocess, sys, time, urllib.request
API = "http://localhost:13305/api/v1"
S = "/tmp/m_samples.jsonl"
CACHE = "/tmp/m_route_cache.json"


def jget(p):
    return json.load(urllib.request.urlopen(API + p, timeout=15))


def procs():
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            cmd = open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode("utf8", "replace").lower()
        except Exception:
            continue
        if "llama-server" not in cmd and "flm" not in cmd.split(" ")[0] and " flm " not in cmd:
            continue
        name = "gemma" if "gemma" in cmd else "qwen36" if "35b" in cmd else "qwen9b" if "9b" in cmd else "flm" if "flm" in cmd else None
        if not name:
            continue
        try:
            st = open(d + "/stat").read().rsplit(")", 1)[1].split()
            out[name] = out.get(name, 0) + int(st[11]) + int(st[12])
        except Exception:
            pass
    return out


def sample():
    gpu = glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")
    npu = glob.glob("/sys/class/accel/accel*/device/power/runtime_status")
    while True:
        rec = {"t": round(time.time(), 1), "gpu": [int(open(p).read()) for p in gpu],
               "npu": [open(p).read().strip() for p in npu], "cpu": procs()}
        with open(S, "a") as f:
            f.write(json.dumps(rec) + "\n")
        time.sleep(2)


def dev():
    for m in jget("/health").get("all_models_loaded", []):
        extra = {k: v for k, v in m.items() if any(s in k for s in ("backend", "device", "ctx", "recipe"))}
        print("  %-34s %s" % (m.get("model_name"), extra))


def boot():
    sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
    print("boot:", sh("uptime -s"), "| now:", sh("date '+%F %T'"))
    print(sh("systemd-analyze 2>/dev/null | head -1"))
    print(sh("journalctl -b -o short-iso --no-pager -u lemond | head -1 | cut -c1-90"))
    print(sh("journalctl -b -o short-iso --no-pager | grep -iE 'preload|workshop' | sed -n '1p;$p' | cut -c1-140"))


def router_lines(since, until):
    out = subprocess.run(["journalctl", "-u", "lemond", "-o", "json", "--since", "@%d" % int(since), "--until", "@%d" % int(until + 2)],
                         capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        try:
            j = json.loads(line)
        except Exception:
            continue
        msg = j.get("MESSAGE", "")
        if isinstance(msg, list):
            msg = bytes(msg).decode("utf8", "replace")
        if "Router collection" in msg:
            rows.append((int(j["__REALTIME_TIMESTAMP"]) / 1e6, msg.rsplit("->", 1)[-1].strip().strip("'").replace("user.", "")))
    return rows


def route(txt, cache):
    if txt in cache:
        return cache[txt]
    body = json.dumps({"model": "user.Space-Router", "route_trace": True, "max_tokens": 1,
                       "messages": [{"role": "user", "content": txt}]}).encode()
    d = json.load(urllib.request.urlopen(urllib.request.Request(API + "/chat/completions", body, {"Content-Type": "application/json"}), timeout=180))["x_lemonade_route"]
    g = [s for s in d.get("trace", []) if "label" in s]
    r = [d["route_to"].replace("user.", ""), d.get("matched_rule") or "default", ("SMALL" if g[0].get("result") else "BIG") if g else None]
    cache[txt] = r
    return r


def report(since=0):
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    c = sqlite3.connect("file:" + os.path.expanduser("~/.local/share/opencode/opencode.db") + "?mode=ro", uri=True)
    sess = {sid: (par, agent or "") for sid, par, agent in c.execute("select id,parent_id,agent from session")}
    root = lambda s: root(sess[s][0]) if s in sess and sess[s][0] else s
    texts, users, calls = {}, [], []
    for mid, sid, md in c.execute("select id,session_id,data from message order by time_created"):
        m = json.loads(md)
        t = m.get("time", {})
        parts = [json.loads(pd) for (pd,) in c.execute("select data from part where message_id=?", (mid,))]
        if m.get("role") == "user":
            texts[mid] = " ".join(p.get("text", "") for p in parts if p.get("type") == "text")
            users.append((t.get("created", 0) / 1000, sid, mid))
        else:
            steps = max(1, sum(1 for p in parts if p.get("type") == "step-start"))
            calls.append((t.get("created", 0) / 1000, (t.get("completed") or t.get("created", 0)) / 1000, sid, m.get("parentID"), bool(m.get("summary")), steps))
    typed = [u for u in users if not sess.get(u[1], (None,))[0] and u[0] >= since and not texts[u[2]].startswith("Continue if you have next steps")]
    samples = [json.loads(l) for l in open(S)] if os.path.exists(S) else []
    tot = {}
    for i, (t0, sid, mid) in enumerate(typed):
        nxt = typed[i + 1][0] if i + 1 < len(typed) else 9e18
        cs = [x for x in calls if t0 - 1 <= x[0] < nxt and root(x[2]) == sid]
        if not cs:
            continue
        t1 = max(x[1] for x in cs)
        rl = router_lines(t0 - 1, t1)
        per = {}
        for _, m in rl:
            per[m] = per.get(m, 0) + 1
        dec, ncall, comp = {}, 0, 0
        for x in cs:
            ncall += x[5]
            if x[4]:
                comp += x[5]
                dec["compaction-call"] = dec.get("compaction-call", 0) + x[5]
                continue
            r = route(texts.get(x[3], ""), cache)
            k = r[1] + (" (gemma %s)" % r[2] if r[2] else " (keyword)" if r[1] != "default" else " (no gemma)")
            dec[k] = dec.get(k, 0) + x[5]
        gem = sum(v for k, v in dec.items() if "gemma" in k)
        sw = [s for s in samples if t0 <= s["t"] <= t1]
        hw = ""
        if sw:
            g = [max(s["gpu"]) for s in sw if s["gpu"]]
            n = [s for s in sw if s["npu"] and "active" in s["npu"]]
            cpu = {k: round((sw[-1]["cpu"].get(k, 0) - sw[0]["cpu"].get(k, 0)) / os.sysconf("SC_CLK_TCK"), 1) for k in sw[-1]["cpu"]}
            hw = "GPU busy avg %d%% max %d%% | NPU active %d/%d samples | CPU-sec %s" % (sum(g) / max(1, len(g)), max(g or [0]), len(n), len(sw), cpu)
        print("== %s  %s  (%s)" % (time.strftime("%H:%M:%S", time.gmtime(t0)), texts[mid][:70].replace("\n", " "), "%dm%02ds" % divmod(int(t1 - t0), 60)))
        print("   router requests: %d %s | OpenCode LLM calls: %d (compaction %d) | other: %d" % (len(rl), per, ncall, comp, len(rl) - ncall))
        print("   decisions: %s | Gemma consulted: %d/%d" % (dec, gem, ncall - comp))
        if hw:
            print("   " + hw)
        for k, v in per.items():
            tot[k] = tot.get(k, 0) + v
    print("TOTAL routed:", tot)
    json.dump(cache, open(CACHE, "w"))


if __name__ == "__main__":
    a = sys.argv[1:] or ["report"]
    {"sample": sample, "dev": dev, "boot": boot}.get(a[0], lambda: report(float(a[1]) if len(a) > 1 else 0))()
