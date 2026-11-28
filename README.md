# Idle Miner Controller

A small, opt-in controller for running XMRig only when a machine is idle. It supports:

- Windows desktop activity detection: keyboard or mouse input stops mining; mining resumes after a configurable idle period.
- Linux X11 desktop activity detection via `xprintidle`.
- Linux server mode: CPU load and an optional application-provided demand endpoint control mining.

The controller starts and stops a local XMRig process. It does not install XMRig, hide the process, change security settings, or send telemetry. Use it only on systems you own or are explicitly authorized to use for mining, and disclose the resource use to affected customers.

## CPU budget

The default `15` is passed to XMRig as `--cpu-max-threads-hint=15`. This is a hint for automatic thread selection, not a hard CPU quota. Depending on the number and type of CPU cores and the XMRig configuration, actual CPU use may differ. To use the hint, keep explicit per-algorithm thread profiles out of the XMRig config. The controller also asks XMRig to use its lowest process priority.

## Requirements

- Python 3.10 or newer; no Python packages are required.
- An XMRig binary and a valid XMRig config containing your own pool and wallet settings.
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

Set `mode` to `desktop`. Windows uses the operating system's last-input timer. Linux uses `xprintidle` in the current X11 session. New input pauses mining on the next poll; `idle_after_seconds` prevents rapid start/stop cycles.

### Linux server

Set `mode` to `server`. Mining pauses when CPU use reaches `pause_above_cpu_percent` or the optional `busy_url` reports active customer work. It resumes only after CPU use remains below `resume_below_cpu_percent` and the endpoint reports `safe_to_mine: true` for `resume_after_seconds`.

If `busy_url` is omitted, the controller uses CPU load alone. CPU load cannot prove that a customer application has no active requests. For accurate customer-aware control, expose a local endpoint that returns, for example:

```json
{"safe_to_mine": false}
```

Return `true` only when there are no active customer jobs or queued requests. Keep this endpoint on loopback or another trusted interface. If it times out, returns invalid JSON, or omits the boolean field, mining remains stopped.

## Configuration

See `config.example.json`. Paths may be absolute or relative to the config file. Important settings:

- `idle_after_seconds`: how long desktop input must be idle before mining starts.
- `cpu_threads_hint_percent`: XMRig automatic thread hint, not a hard CPU limit.
- `server.pause_above_cpu_percent`: immediately stop mining above this CPU usage.
- `server.resume_below_cpu_percent`: require CPU to fall below this lower threshold before resuming.
- `server.resume_after_seconds`: how long the server must remain idle before resuming.
- `server.busy_url`: optional local customer-work signal endpoint.

## Running as a service

For Linux, run under a dedicated unprivileged account and use systemd to restart the controller. The example unit is in `contrib/systemd/idle-miner-controller.service`; set `xmrig.log` to `/var/log/idle-miner-controller/xmrig.log` when using it. `KillMode=control-group` ensures XMRig is stopped if systemd stops the service. The controller itself does not need root. Do not run XMRig on customer capacity unless your terms, customer agreements, and hosting provider permit it.

For Windows, configure Task Scheduler to run the controller at startup under the account that owns the XMRig config. The controller attaches XMRig to a kill-on-close Windows Job Object so the miner is terminated if the controller exits.

## Limitations

- Desktop input detection is implemented for Windows and Linux X11. Wayland and macOS are not currently supported.
- Server mode uses CPU utilization plus the optional demand endpoint; it does not inspect application internals by itself.
- The 15% XMRig setting is approximate. For a strict CPU quota, use an OS-level quota configured for your deployment.

## License

This controller is MIT licensed. XMRig is a separate project with its own license and distribution terms.
