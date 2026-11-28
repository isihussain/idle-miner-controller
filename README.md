# Idle Miner Controller

**Let XMRig work only while your machine is idle.** This lightweight, opt-in controller pauses mining when a person returns to a desktop or when a server becomes busy.

[![Windows](https://img.shields.io/badge/Windows-supported-357EC7?logo=windows&logoColor=white)](#platform-support) [![Linux](https://img.shields.io/badge/Linux-supported-FCC624?logo=linux&logoColor=111111)](#platform-support) [![macOS](https://img.shields.io/badge/macOS-supported-8A8A8A?logo=apple&logoColor=white)](#platform-support) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![MIT License](https://img.shields.io/badge/License-MIT-39A675.svg)](LICENSE)

**Read this in:** [English](README.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md)

![Animated overview: idle detected, low-load mining, user returns, miner paused](docs/idle-flow.gif)

## Platform support

| Operating system | Desktop activity mode | Headless server mode |
| --- | --- | --- |
| **Windows** | Supported — keyboard/mouse activity pauses XMRig | Supported — CPU load controls mining |
| **macOS** | Supported — Quartz input monitoring; pauses on MacBook battery | CPU server mode is not implemented |
| **Linux** | Supported on **X11** with `xprintidle`; Wayland is not implemented | Supported — CPU load and optional customer-work signal |

Server mode is especially useful for Ubuntu and Debian hosts. CPU-only monitoring cannot tell whether an application has queued customer work; use the optional demand endpoint for that signal.

## What it does

- Starts and stops a local XMRig child process; it does not download or install the miner.
- Waits for the configured desktop idle period, or checks server CPU/demand signals.
- Converts the configured CPU percentage into an XMRig thread limit and requests the lowest process priority.
- Fails closed: unavailable activity/CPU readings or an invalid demand response keep mining stopped.
- Keeps control local. Optional OpenRouter summaries are disabled by default and never make mining decisions.

This is a resource-use controller, not a profitability tool. Use it only on machines you own or are authorized to use, and make sure mining is permitted by your customer agreements and hosting provider.

## Requirements

- Python **3.10 or newer**.
- A separately installed XMRig binary and an XMRig JSON config with your pool and wallet settings.
- Linux desktop mode: an X11 session and `xprintidle` (for example, `sudo apt install xprintidle`). Headless Linux should use `server` mode. Wayland desktop idle detection is not available.
- macOS desktop mode uses the built-in Core Graphics/Quartz API. No additional Python package is required.

## Quick start

1. Get XMRig from the [official releases](https://github.com/xmrig/xmrig/releases) or build it from the [official source](https://github.com/xmrig/xmrig). This project does not bundle it.
2. Copy `xmrig-config.example.json` to `xmrig-config.json`. Set your pool and wallet, then restrict access to this file to the account running the controller.
3. Copy `config.example.json` to `config.json`. Set `xmrig.executable` to your XMRig binary and `xmrig.config` to the config you just created.
4. From the repository directory, install and start the controller:

   **macOS / Linux**

   ```sh
   python3 -m pip install .
   idle-miner-controller --config config.json
   ```

   **Windows**

   ```powershell
   py -m pip install .
   idle-miner-controller --config config.json
   ```

Mining starts disabled. In desktop mode, the controller waits until `idle_after_seconds` has elapsed since the last input. In server mode, CPU use must stay below the resume threshold for the configured period; if a `busy_url` is set, it must also report that mining is safe.

## Modes and resource limits

### Desktop mode

Set `"mode": "desktop"`. Windows reads the OS last-input timer; macOS reads Quartz input idle time; Linux reads X11 idle time through `xprintidle`. Keyboard or mouse activity pauses XMRig on the next poll. `idle_after_seconds` sets the quiet period before it can resume.

### Linux server mode

Set `"mode": "server"`. The controller stops mining when CPU use reaches `pause_above_cpu_percent`. It resumes only after CPU use is at or below `resume_below_cpu_percent` for `resume_after_seconds` and, if configured, a trusted demand endpoint reports no customer work.

For example, the endpoint can return:

```json
{"safe_to_mine": false}
```

Return `true` only when customer jobs and queued requests are clear. Keep this endpoint on loopback or another trusted network. A timeout, malformed response, or missing boolean keeps the miner stopped. If `busy_url` is omitted, the controller uses CPU load alone.

### Understanding the 15% setting

`cpu_threads_hint_percent` becomes an XMRig thread count: logical CPU count × percentage, rounded down, with a minimum of one thread. On an 8-thread machine, **15% means one thread (about 12.5%)**. Thread counts are discrete, so this is not a strict OS-enforced CPU quota. Use your operating system's CPU limits when a hard cap is required.

On macOS, XMRig is also started with its battery-pause option, so it pauses when a MacBook switches to battery power.

## Optional OpenRouter summaries

Set `openrouter.enabled` to `true` in `config.json` and choose a model. The key is read from the environment variable named by `openrouter.api_key_env` (default: `OPENROUTER_API_KEY`); it is not stored in the config file. Requests use the [OpenRouter Chat Completions API](https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request).

On mining state changes, the controller may send a small, whitelisted status snapshot: mode, state, reason, and the relevant coarse CPU/idle/demand values. It never sends pool URLs, wallet addresses, file paths, or host names. OpenRouter writes a short summary to the log; the summary cannot start or stop XMRig. Requests are asynchronous and rate-limited, and API errors do not affect miner control. Leave the feature disabled if you do not want status data sent to OpenRouter and its selected model/provider. Check model pricing before choosing a paid model; `openrouter/free` is only the example setting.

For systemd, store `OPENROUTER_API_KEY` in a restricted environment file; for desktop use, set it in the controller user's environment.

## Configuration and service setup

`config.example.json` documents the available settings. Paths can be absolute or relative to the config file. The main controls are:

| Setting | Purpose |
| --- | --- |
| `idle_after_seconds` | Desktop quiet period before XMRig can start |
| `cpu_threads_hint_percent` | Percentage used to calculate XMRig thread count |
| `server.pause_above_cpu_percent` | CPU threshold that pauses mining |
| `server.resume_below_cpu_percent` | Lower CPU threshold required before resuming |
| `server.resume_after_seconds` | Required low-load period before resuming |
| `server.busy_url` | Optional customer-work safety signal endpoint |
| `openrouter.enabled` | Optional AI status summaries; off by default |

For Linux, run under a dedicated unprivileged account. An example unit is in [`contrib/systemd/idle-miner-controller.service`](contrib/systemd/idle-miner-controller.service); configure its paths and log directory for your host. `KillMode=control-group` stops XMRig when systemd stops the controller. The controller does not need root.

For Windows, use Task Scheduler to run the controller under the account that owns the XMRig config. A Windows Job Object ties the miner lifetime to the controller process.

## Upstream projects and integrations

This repository is an **orchestration layer**, not a fork or bundled copy of the miner.

| Project / API | How this controller uses it |
| --- | --- |
| [XMRig](https://github.com/xmrig/xmrig) | External mining process, configured and started/stopped by this controller. XMRig provides official binaries for Windows, Linux, and macOS. |
| [OpenRouter](https://openrouter.ai/) | Optional status-summary API integration; disabled by default and never part of the control policy. |
| Windows Win32 / macOS Core Graphics / Linux X11 | Native or system-provided input-idle signals for desktop mode. |
| [`xprintidle`](https://github.com/g0hl1n/xprintidle) | Reads X11 idle time on Linux desktops. |

The **MIT license in this repository applies to this controller's code**. XMRig is a separate [GPL-3.0 project](https://github.com/xmrig/xmrig/blob/master/LICENSE) with its own licensing and distribution terms. Obtain and distribute it separately in accordance with those terms.

## Build from source

The controller is a pure-Python package with no runtime Python dependencies:

```sh
python3 -m compileall -q src
python3 -m pip install build
python3 -m build
```

The wheel and source archive are written to `dist/`.

## License

This controller is released under the [MIT License](LICENSE).
