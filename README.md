# Idle Miner Controller

A small, opt-in controller for running XMRig only when a machine is idle. It supports:

- Windows desktop activity detection: keyboard or mouse input stops mining; mining resumes after a configurable idle period.
- macOS desktop mode uses Quartz to monitor keyboard, mouse, and tablet input; new input pauses mining.
- Linux X11 desktop activity detection via `xprintidle`.
- Linux server mode: CPU load and an optional application-provided demand endpoint control mining.

The controller starts and stops a local XMRig process. It does not install XMRig, hide the process, or change security settings. It sends no telemetry unless the optional OpenRouter summaries are enabled. Use it only on systems you own or are explicitly authorized to use for mining, and disclose the resource use to affected customers.

## CPU budget

The controller converts the percentage into a maximum thread count by multiplying it by the logical CPU count and rounding down, with a minimum of one thread. It passes that count to XMRig as `--threads=N` and also passes `--cpu-max-threads-hint`. For example, 15% on an 8-thread machine is one thread (about 12.5%). Thread counts are discrete, so this is not an OS-enforced CPU quota. The controller also asks XMRig to use its lowest process priority. On macOS, XMRig pauses when a MacBook switches to battery power.

## Requirements

- Python 3.10 or newer; no Python packages are required.
- An XMRig binary and a valid XMRig config containing your own pool and wallet settings.
- macOS desktop mode uses the built-in Core Graphics/Quartz API and needs no extra Python package.
- Linux desktop mode: X11 and `xprintidle`. Headless Ubuntu/Debian servers should use `server` mode. Generic Wayland idle detection is not implemented.

## Setup

1. Install XMRig from its official release or build it from source: <https://github.com/xmrig/xmrig>.
2. Copy `xmrig-config.example.json` to `xmrig-config.json`, replace the pool and wallet placeholders, and keep the file readable only by the account that runs the controller.
3. Copy `config.example.json` to `config.json`, then set `xmrig.executable` and `xmrig.config` to the correct paths.
4. Install the controller, then start it in the foreground first:

   ```sh
   python -m pip install .
   idle-miner-controller --config config.json
   ```

   On Windows, use `py -m pip install .` if needed, then run `idle-miner-controller --config config.json`.

The controller starts with mining disabled. In desktop mode, it starts XMRig only after the configured idle period. In server mode, it starts only after CPU use stays below the resume threshold for the configured duration. Any read failure or invalid demand response is treated as busy.

## Modes

### Desktop

Set `mode` to `desktop`. Windows uses the operating system's last-input timer; macOS reads Quartz input time; Linux uses `xprintidle` in the current X11 session. New input pauses mining on the next poll; `idle_after_seconds` prevents rapid start/stop cycles.

### Linux server

Set `mode` to `server`. Mining pauses when CPU use reaches `pause_above_cpu_percent` or the optional `busy_url` reports active customer work. It resumes only after CPU use remains below `resume_below_cpu_percent` and the endpoint reports `safe_to_mine: true` for `resume_after_seconds`.

If `busy_url` is omitted, the controller uses CPU load alone. CPU load cannot prove that a customer application has no active requests. For accurate customer-aware control, expose a local endpoint that returns, for example:

```json
{"safe_to_mine": false}
```

Return `true` only when there are no active customer jobs or queued requests. Keep this endpoint on loopback or another trusted interface. If it times out, returns invalid JSON, or omits the boolean field, mining remains stopped.

## Optional OpenRouter summaries

Set `openrouter.enabled` to `true` and choose a model in `config.json`. The controller reads the key from the environment variable named by `openrouter.api_key_env` (default `OPENROUTER_API_KEY`). The key is never stored in controller config or sent to GitHub. OpenRouter calls are asynchronous and rate-limited; a missing key or API failure cannot delay or change miner control.

Requests use OpenRouter's [Chat Completions API](https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request).

The AI receives a small status snapshot only when mining starts or stops: mode, state-change reason, and the relevant coarse CPU, idle-time, or safe-to-mine boolean. It does not receive pool URLs, wallet addresses, file paths, or host names. The model can write a short status note to the log, but its response is never used to start or stop mining. When enabled, this snapshot is sent to OpenRouter and routed to the selected model/provider. Keep `enabled` false if you do not want to send telemetry. Check model pricing before selecting a paid model; `openrouter/free` is only the example model setting.

For systemd, put `OPENROUTER_API_KEY=...` in `/etc/idle-miner-controller/secrets.env` and restrict that file to the service administrator. The provided unit loads it as an environment file. For desktop use, set the environment variable in the account that runs the controller.

## Configuration

See `config.example.json`. Paths may be absolute or relative to the config file. Important settings:

- `idle_after_seconds`: how long desktop input must be idle before mining starts.
- `cpu_threads_hint_percent`: maximum XMRig thread percentage calculated from the logical CPU count; thread rounding means it is not a hard CPU quota.
- `server.pause_above_cpu_percent`: immediately stop mining above this CPU usage.
- `server.resume_below_cpu_percent`: require CPU to fall below this lower threshold before resuming.
- `server.resume_after_seconds`: how long the server must remain idle before resuming.
- `server.busy_url`: optional local customer-work signal endpoint.
- `openrouter.enabled`: enables optional, rate-limited status summaries; disabled by default.
- `openrouter.model`: OpenRouter model slug.
- `openrouter.min_interval_seconds`: minimum delay between AI requests.

## Running as a service

For Linux, run under a dedicated unprivileged account and use systemd to restart the controller. The example unit is in `contrib/systemd/idle-miner-controller.service`; set `xmrig.log` to `/var/log/idle-miner-controller/xmrig.log` when using it. `KillMode=control-group` ensures XMRig is stopped if systemd stops the service. The controller itself does not need root. Do not run XMRig on customer capacity unless your terms, customer agreements, and hosting provider permit it.

For Windows, configure Task Scheduler to run the controller at startup under the account that owns the XMRig config. The controller attaches XMRig to a kill-on-close Windows Job Object so the miner is terminated if the controller exits.

## Limitations

- Desktop input detection is implemented for Windows, macOS, and Linux X11. Wayland is not currently supported.
- Server mode uses CPU utilization plus the optional demand endpoint; it does not inspect application internals by itself.
- The 15% setting is converted to a thread count (one thread on an 8-thread CPU). For a strict CPU quota, use an OS-level quota configured for your deployment.

## License

This controller is MIT licensed. XMRig is a separate project with its own license and distribution terms.
