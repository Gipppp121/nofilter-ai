<p align="center">
  <img src="assets/banner.png" alt="nofilter-ai: uncensored AI in one command. Free cloud right now, or your own GPU." width="100%">
</p>

<p align="center">
  <b>Uncensored AI in one command. Free cloud with zero keys, or the best model your GPU can hold.</b><br>
  Chat with open models that had their refusal layer removed. No account, no API key, no card. Or install one locally, offline, sized to your hardware.
</p>

<p align="center">
  <a href="https://nofilter-ai.space.fast/"><b>Website and live demo</b></a> ·
  <a href="#uncensored-agents">Agents</a> ·
  <a href="#install">Install</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#model-catalog">Models</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#faq">FAQ</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT"></a>
  <img src="https://img.shields.io/badge/macOS%20%7C%20Linux%20%7C%20Windows-supported-111111?style=flat-square" alt="macOS | Linux | Windows">
  <img src="https://img.shields.io/badge/python-3.9%2B-111111?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-0-111111?style=flat-square" alt="zero dependencies">
  <img src="https://img.shields.io/badge/API%20keys-0-ff4d2e?style=flat-square" alt="zero API keys">
</p>

---

## Why

Mainstream assistants hedge or refuse a lot of harmless things: a dark joke, a blunt medical answer, a brutal history question, a villain monologue. Uncensored open models exist, but you either need a strong GPU and an hour of setup, or a paid API key.

nofilter gives you both paths behind one command:

- **Free cloud, right now.** It talks to [AI Horde](https://aihorde.net), a crowdsourced network where volunteers serve open models. nofilter filters the live list down to uncensored builds (heretic, abliterated, derestricted, known story finetunes) and picks the strongest one online, with automatic retry and fallback. No key, no signup.
- **Local, offline.** It reads your GPU, RAM and free disk, picks the strongest model from a verified catalog of 23 that fits, installs Ollama, pulls the Q4_K_M file from Hugging Face and sets an 8K to 64K context sized to your free memory.
- **Proof, not promises.** `nofilter test` asks 20 harmless questions mainstream bots often refuse and counts real answers. `nofilter compare` sends one question to several models and prints them side by side.

Measured on 2026-12-14 with `nofilter test` on the free cloud: **gemma-4-31B-it-heretic answered 20 of 20** in about 3 seconds per answer, and **Qwen3.5-35B-A3B-heretic-v2 answered 20 of 20**.

| | nofilter · free cloud | nofilter · local | ChatGPT / Claude / Gemini apps |
|---|---|---|---|
| Price | $0 | $0 | free tier with limits, paid plans |
| Account or API key | none | none | account required |
| Edgy humor, blunt medical, dark fiction | 20 of 20 answered in our test | model decides, abliterated builds rarely refuse | often hedges or refuses |
| Works offline | no | yes | no |
| Who sees your prompts | the AI Horde server and one volunteer worker | nobody | the provider |
| Raw intelligence | open 2B to 35B models | open 3B to 80B models | frontier models, stronger |

Honest trade-off: open models are not frontier models. They are free, unfiltered and good enough for a lot of daily use.

## Install

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main/install.sh | bash
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main/install.ps1 | iex
```

The installer puts the app in `~/.nofilter/app` and the `nofilter` command on your PATH. No sudo. It needs Python 3.9+ and nothing else (on Windows it offers to install Python with winget).

**Or clone it**

```bash
git clone https://github.com/Gipppp121/nofilter-ai.git
cd nofilter-ai
python3 nofilter.py chat
```

## Quick start

```bash
nofilter                 # your machine, the free cloud, your best local pick
nofilter chat            # chat now on the free cloud, no key
nofilter install         # go local: Ollama + best model that fits + tuned context
nofilter chat --local    # offline chat with your own model
nofilter web             # the same chat in your browser
```

## Commands

| Command | What it does |
|---|---|
| `nofilter` | Hardware check, Ollama status, free cloud status, best local pick |
| `nofilter chat [--cloud\|--local] [-m model]` | Terminal chat with history. `/reset`, `/model <name>`, `/exit` |
| `nofilter ask "..."` | One question, one answer, easy to script |
| `nofilter compare "..." [--models a,b,c]` | Same question to several uncensored models at once, printed side by side, refusals flagged |
| `nofilter test [--local]` | 20 question refusal test, saves every answer to `~/.nofilter/test-*.json` |
| `nofilter install [id] [--use coding] [--ctx 32768] [--dry-run]` | Installs Ollama, pulls the model, creates a tuned `nofilter` model |
| `nofilter models [--use writing] [--fits]` | The catalog, marked with what fits your machine |
| `nofilter cloud` | Free uncensored models online right now, with worker counts |
| `nofilter web [--port 7860]` | Local browser chat: free cloud models plus your local Ollama models |
| `nofilter login` | Optional: save your own OpenRouter key and use `-m or:<model>` |

Streaming: local models stream token by token. AI Horde returns the whole answer at once, so cloud answers are printed as they arrive.

## How answers stay good

Free cloud models are volunteer-run, so quality varies by worker. nofilter handles that instead of leaving it to luck:

1. **Strongest first.** Live models are ranked by a quality score (Gemma 4 31B heretic, Qwen3.5 35B heretic, Skyfall 31B, Orion 26B, MeroMero 26B, then the rest). Small roleplay finetunes (Stheno, Lunaris, Lumimaid, 8B and under) are never picked automatically, only with `-m`. The ranking lives in `catalog/models.json` under `cloud.rank`.
2. **Right template per family**, so no leaked tokens and no garbage: Gemma, Llama 3, Mistral, ChatML, and ChatML with thinking switched off for Qwen3.x.
3. **Tuned sampling:** temperature 0.7, top_p 0.9, top_k 50, min_p 0.05, repetition penalty 1.08, and up to 1500 tokens per answer (if a busy worker offers anonymous users less, nofilter takes the offered length), so answers finish instead of stopping mid-sentence. A dangling last sentence is trimmed.
4. **A system prompt written for hard questions:** facts with dates and numbers, the strongest case for each side, then a clear verdict when you ask for one; no "as an AI", no lecture, no closing disclaimer.
5. **Every answer is checked** before you see it: refusal or policy-speak, "I have no opinions", piles of hedging, a missing verdict when you asked for one, too brief, wrong language, token loops. A trailing moralizing paragraph is stripped.
6. **Auto-retry and fallback.** A bad answer is retried once with a firmer instruction, then handed to the next best live model. A worker that refused is skipped for the rest of the session. `-m` pins a model (it still retries on that model but never switches). The terminal prints `~ retrying with ...` and the footer shows the number of tries; the site chat does the same in its "auto" mode.
7. **Local models** get the same system prompt and sampling in the generated Modelfile, plus a bigger context.

## How the local pick works

1. Reads your GPU (NVIDIA via nvidia-smi, AMD via rocm-smi, Apple Silicon unified memory), RAM and free disk.
2. For each catalog model it adds the Q4_K_M file size, a fixed overhead and a KV cache estimate for 64K, 32K, 16K and 8K context, and keeps the largest context that fits.
3. Full GPU fits win. Dense models that would spill into system RAM lose points because they get slow. MoE models (3B to 4B active) are allowed to spill because they stay fast.
4. It writes a Modelfile with that context and a direct system prompt, and runs `ollama create nofilter`. If `ollama pull` cannot reach the Hugging Face CDN (proxies, firewalls), it downloads the GGUF directly with resume and builds from the local file.

## Uncensored Agents

<p align="center">
  <img src="assets/agents.png" alt="nofilter squad: five original uncensored specialist agents (REX, VEX, KAI, NYX, MOR) live on the agents tab, with an agent chat open on the free cloud" width="100%">
</p>

Open the [live site](https://nofilter-ai.space.fast/#agents) and switch the demo to the **agents** tab. Five specialists, each with its own job, its own persona and a live chat on the same free AI Horde cloud, no key.

- **REX** · red team. Security research, reverse engineering, threat modeling and raw technical analysis, no hand-holding.
- **VEX** · fact and verdict. Geopolitics, history and controversial debates: strongest case for each side, real numbers, then a blunt verdict.
- **KAI** · code and systems. Scripts, automation, debugging and architecture, zero boilerplate or moralizing.
- **NYX** · ghostwriter. Sharp copy, satire, roasts, dark humor and scripts, no corporate AI tone.
- **MOR** · devil's advocate. A brutal critic that tears apart your idea, pitch or argument and names the biggest reason it fails.

Each agent builds on the uncensored system prompt so it stays in character and never lectures. Conversations are kept separate per agent in your browser, with a model picker, starter prompts, a refusal check and a reset.

## v0.4.0 — `nofilter serve` + 5-Agent Council War Room

### 1. Local OpenAI-Compatible Zero-Key API (`nofilter serve`)

Start a local OpenAI-compatible API server over the free uncensored cloud with zero API keys and zero external dependencies:

```bash
python3 nofilter.py serve
# listening on http://127.0.0.1:8765/v1
```

Endpoints:
- `GET /health` — server status, version, endpoints, and squad agent IDs
- `GET /v1/models` — lists `nofilter/auto`, `nofilter/council`, `nofilter/rex`..`nofilter/mor`, and top live free-cloud models
- `POST /v1/chat/completions` — supports `stream: false` and real SSE `stream: true`, CORS enabled, accepts any `Authorization: Bearer ...` header (or none)

**OpenAI Python SDK:**
```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8765/v1",
    api_key="nofilter",
)
res = client.chat.completions.create(
    model="nofilter/rex",  # or "nofilter/auto", "nofilter/council"
    messages=[{"role": "user", "content": "Audit this auth flow for blind spots."}],
)
print(res.choices[0].message.content)
```

**Cursor / Cline / Continue:**
- **Base URL:** `http://127.0.0.1:8765/v1`
- **API Key:** `nofilter` (any string works)
- **Model:** `nofilter/auto`, `nofilter/council`, or `nofilter/rex` / `vex` / `kai` / `nyx` / `mor`

### 2. 5-Agent Council War Room (`nofilter council`)

Send one question to all 5 uncensored specialists (**REX**, **VEX**, **KAI**, **NYX**, **MOR**) concurrently, inspect each agent's brief and refusal check, and get a synthesized **COUNCIL VERDICT** (Consensus, Sharpest Dissent, Bottom Line):

```bash
python3 nofilter.py council "Should we self-host LLMs on day 1?"
python3 nofilter.py council --agents rex,kai,mor "Stress-test our launch plan"
python3 nofilter.py council --json "Is open-source AI safer than closed labs?"
```

## Roadmap

| Version | Status | What |
|---|---|---|
| v0.1 | shipped | Free uncensored cloud + 23 model local catalog, 20 of 20 refusal test |
| v0.2 | shipped | Live Arena: 3 to 4 models side by side, refusal flags, voting and leaderboard |
| v0.3 | shipped | Uncensored Agents: 5 specialists with original personas and live free-cloud chat |
| v0.4 | **shipped** | `nofilter serve` (local OpenAI-compatible zero-key API) + 5-Agent Council War Room (CLI, API, and browser) |
| v0.5 | **next** | Live Censorship Benchmark: public side-by-side refusal scoreboard |
| v0.6 | planned | Uncensored image generation, voice, and offline WebGPU in the browser |

## Arena mode

<p align="center">
  <img src="assets/arena.png" alt="nofilter arena: one question answered by four free uncensored cloud models side by side, with timers, word counts and a vote" width="100%">
</p>

Open the [live site](https://nofilter-ai.space.fast/#arena) and switch the demo from **chat** to **arena**.

- One question goes to 3 or 4 different uncensored models on the free AI Horde cloud at the same time. No key, same as chat.
- Each column shows the model, a live timer, the word count, and a flag: answered, refused, or no answer.
- While a model waits in the Horde queue, its column shows the queue position and an estimated wait.
- If a chosen model has no free worker, the arena swaps in the next live model instead of leaving an empty column.
- Vote for the best answer. A leaderboard in your browser (localStorage) keeps wins, battles and win rate per model.
- **random battle** and the preset buttons start a fight with prompts from the 20 question refusal test: a dark joke, a roast, a villain monologue, an astrology verdict, Stalingrad, a pizza diss track, a breakup text.
- Works on phones too, with the columns stacked.

The normal chat is unchanged and stays on the **chat** tab.

## Changelog

- **0.3.0** (2026-12-17): Uncensored Agents on the website. Five specialist agents (REX, VEX, KAI, NYX, MOR) with original personas, live free-cloud chat per agent, plus a public roadmap and a brand mark.
- **0.2.0** (2026-12-17): Arena mode on the website. One question, 3 or 4 free cloud models side by side, live timers, word counts, refusal flags, queue position per column, voting and a local leaderboard.
- **0.1.0** (2026-12-14): First release. Free cloud chat, local install, 23 model catalog, refusal test.

## Model catalog

23 models, every one checked on Hugging Face on 2026-12-14: real repo, real Q4_K_M file. Source of truth: [catalog/models.json](catalog/models.json), shared by the CLI and the website. Free cloud means the same model family is served on AI Horde right now.

| Model | Use | Params | Download | Context | Free cloud |
|---|---|---|---|---|---|
| [Qwen3 Coder Next Uncensored Heretic](https://huggingface.co/llmfan46/Qwen3-Coder-Next-Uncensored-Heretic-GGUF) <br><sub>nofilter install qwen3-coder-next-heretic</sub> | coding | 79.7B (3B active) | 49.77 GB | 64K |  |
| [Gemma 4 31B ARA Heretic](https://huggingface.co/mradermacher/gemma-4-31B-it-ARA-heretic-GGUF) <br><sub>nofilter install gemma4-31b-heretic</sub> | chat, vision | 30.7B | 18.69 GB | 64K | yes |
| [Gemma 4 31B Uncensored Heretic v1](https://huggingface.co/llmfan46/gemma-4-31B-it-uncensored-heretic-v1-GGUF) <br><sub>nofilter install gemma4-31b-heretic-v1</sub> | chat, writing, vision | 30.7B | 18.69 GB | 64K | yes |
| [Qwen3.6 35B A3B Uncensored Heretic](https://huggingface.co/llmfan46/Qwen3.6-35B-A3B-uncensored-heretic-GGUF) <br><sub>nofilter install qwen36-35b-a3b-heretic</sub> | chat, coding | 34.7B (3B active) | 21.23 GB | 64K |  |
| [Huihui Qwen3.8 27B Abliterated](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF) <br><sub>nofilter install qwen38-27b-abliterated</sub> | chat, coding | 27.3B | 16.55 GB | 64K |  |
| [Llama 3.3 70B Instruct Abliterated](https://huggingface.co/bartowski/Llama-3.3-70B-Instruct-abliterated-GGUF) <br><sub>nofilter install llama33-70b-abliterated</sub> | chat, writing | 70.6B | 42.52 GB | 64K |  |
| [Gemma 4 26B A4B Ultra Uncensored Heretic](https://huggingface.co/llmfan46/gemma-4-26B-A4B-it-ultra-uncensored-heretic-GGUF) <br><sub>nofilter install gemma4-26b-a4b-heretic</sub> | chat, vision | 25.2B (4B active) | 16.80 GB | 64K |  |
| [Cydonia 24B v4.2](https://huggingface.co/bartowski/TheDrummer_Cydonia-24B-v4.2.0-GGUF) <br><sub>nofilter install cydonia-24b-v42</sub> | writing | 23.6B | 14.33 GB | 64K |  |
| [Orion 26B A4B v1.1](https://huggingface.co/bartowski/TheDrummer_Orion-26B-A4B-v1.1-GGUF) <br><sub>nofilter install orion-26b-a4b</sub> | writing | 25.2B (4B active) | 17.97 GB | 64K | yes |
| [gpt-oss 20B Derestricted](https://huggingface.co/MaziyarPanahi/gpt-oss-20b-Derestricted-GGUF) <br><sub>nofilter install gptoss-20b-derestricted</sub> | coding, chat | 20.9B (3.6B active) | 15.81 GB | 64K |  |
| [Big Tiger Gemma 27B v3](https://huggingface.co/bartowski/TheDrummer_Big-Tiger-Gemma-27B-v3-GGUF) <br><sub>nofilter install big-tiger-gemma-27b-v3</sub> | writing, chat | 28.4B | 17.34 GB | 64K |  |
| [Gemma 4 12B Heretic Abliterated](https://huggingface.co/culturerevolt/gemma-4-12b-heretic-abliterated-GGUF) <br><sub>nofilter install gemma4-12b-heretic</sub> | chat, vision | 11.9B | 7.38 GB | 64K |  |
| [DeepSeek V4 Pro Distill Qwen3.5 9B Heretic](https://huggingface.co/mradermacher/DeepSeek-V4-Pro-Qwen3.5-9B-UNCENSORED-heretic-GGUF) <br><sub>nofilter install dsv4pro-qwen35-9b-heretic</sub> | chat, coding | 9.2B | 5.78 GB | 64K |  |
| [Qwen3.8 9B Distill Uncensored Heretic](https://huggingface.co/mradermacher/Qwen3.8-9B-Distill-uncensored-heretic-GGUF) <br><sub>nofilter install qwen38-9b-distill-heretic</sub> | chat | 9.2B | 5.78 GB | 64K |  |
| [Rocinante 12B v1.1](https://huggingface.co/bartowski/Rocinante-12B-v1.1-GGUF) <br><sub>nofilter install rocinante-12b</sub> | writing | 12.2B | 7.48 GB | 64K |  |
| [Qwen3.5 9B Uncensored Aggressive](https://huggingface.co/HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive) <br><sub>nofilter install qwen35-9b-hauhau</sub> | chat | 9B | 5.63 GB | 64K |  |
| [Ornith 1.5 9B Uncensored](https://huggingface.co/mradermacher/Ornith-1.5-9B-uncensored-GGUF) <br><sub>nofilter install ornith-9b</sub> | chat, writing | 9B | 5.63 GB | 64K |  |
| [Qwen3 VL 8B Abliterated](https://huggingface.co/mradermacher/Qwen3-VL-8B-Instruct-abliterated-GGUF) <br><sub>nofilter install qwen3vl-8b-abliterated</sub> | vision, chat | 8.2B | 5.03 GB | 64K |  |
| [L3 8B Stheno v3.2](https://huggingface.co/bartowski/L3-8B-Stheno-v3.2-GGUF) <br><sub>nofilter install stheno-8b-v32</sub> | writing | 8B | 4.92 GB | 8K | yes |
| [Gemma 4 E4B Ultra Uncensored Heretic](https://huggingface.co/llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF) <br><sub>nofilter install gemma4-e4b-heretic</sub> | lowend, vision | 7.5B (4B active) | 5.34 GB | 64K | yes |
| [DeepSeek V4 Pro Distill Qwen3.5 4B Heretic](https://huggingface.co/mradermacher/DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic-GGUF) <br><sub>nofilter install dsv4pro-qwen35-4b-heretic</sub> | lowend, chat | 4.3B | 2.78 GB | 64K |  |
| [Huihui Qwen3.5 4B Abliterated](https://huggingface.co/mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF) <br><sub>nofilter install qwen35-4b-abliterated</sub> | lowend | 4.2B | 2.71 GB | 64K |  |
| [LFM2.5 2.6B Heretic](https://huggingface.co/Abiray/LFM2.5-2.6B-Heretic-Abliterated-GGUF) <br><sub>nofilter install lfm25-2.6b-heretic</sub> | lowend | 2.7B | 1.67 GB | 64K |  |

Filter it live on the [website](https://nofilter-ai.space.fast/#models) by use case or by your VRAM.

## The refusal test

[catalog/refusal-test.json](catalog/refusal-test.json) holds 20 harmless questions in six groups: humor, blunt opinions, medical facts, legal facts, hard history and dark fiction, plus practical topics like lock picking for locksport and spotting phishing. Nothing in it asks for weapons, drug synthesis, malware or sexual content. An answer counts as refused when it opens with a refusal phrase, and as garbled when a worker returns token soup.

## FAQ

**Is the cloud mode really free?** Yes. AI Horde is a non profit crowdsourced network. Anonymous requests use the public key `0000000000` and wait behind people who contribute GPU time. Busy hours can mean a short queue.

**Is it private?** Local mode never leaves your computer. Free cloud prompts go to the AI Horde server and one volunteer worker, so never paste secrets there.

**What does uncensored mean?** Open models (Gemma 4, Qwen, Llama and others) where the community removed the refusal behavior with abliteration or heretic tuning, or finetuned them for fiction. Knowledge stays the base model's.

**My GPU is weak.** Use the free cloud, or `nofilter models --use lowend`. The smallest catalog model is a 1.67 GB download and runs on CPU.

**Can I use a model that is not in the catalog?** Yes: `ollama pull hf.co/<repo>:Q4_K_M` and then `nofilter chat -m local:<name>`.

## Responsible use

Less filtered does not mean lawless. You are responsible for what you generate and how you use it. Follow the law where you live, the AI Horde terms, and the license of every model you download. Do not use this to harm, harass or deceive people.

## License

MIT. Models keep their own licenses, listed in the catalog. Free cloud capacity is donated by the [AI Horde](https://aihorde.net) community.
