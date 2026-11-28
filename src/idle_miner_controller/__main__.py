from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path

from . import __version__
from .activity import ActivityUnavailable, idle_seconds
from .config import Config, load_config
from .cpu import CpuSampler
from .demand import safe_to_mine
from .miner import MinerProcess
from .policy import ServerPolicy


LOG = logging.getLogger("idle_miner_controller")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run XMRig only while a machine is idle")
    parser.add_argument("--config", type=Path, required=True, help="Path to controller JSON config")
    parser.add_argument("--version", action="version", version=f"Idle Miner Controller {__version__}")
    return parser


def run(config: Config) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    miner = MinerProcess(config)
    stopping = False

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    for signal_name in ("SIGINT", "SIGTERM"):
        if hasattr(signal, signal_name):
            signal.signal(getattr(signal, signal_name), request_stop)

    cpu_sampler = CpuSampler()
    server_policy = ServerPolicy(
        config.resume_below_cpu_percent,
        config.pause_above_cpu_percent,
        config.resume_after_seconds,
    )
    desktop_mining = False
    last_target = False
    next_start_at = 0.0

    LOG.info("Controller %s started in %s mode; mining starts disabled", __version__, config.mode)
    try:
        while not stopping:
            now = time.monotonic()
            target = False
            try:
                if config.mode == "desktop":
                    idle_for = idle_seconds()
                    if idle_for >= config.idle_after_seconds:
                        desktop_mining = True
                    else:
                        desktop_mining = False
                    target = desktop_mining
                    if target != last_target:
                        LOG.info("Desktop input idle for %.1fs; mining %s", idle_for, "enabled" if target else "paused")
                else:
                    cpu_percent = cpu_sampler.sample_percent()
                    safe_signal: bool | None = None
                    if config.busy_url:
                        safe_signal = safe_to_mine(config.busy_url, config.busy_url_timeout_seconds)
                    target = server_policy.update(cpu_percent, safe_signal, now)
                    if cpu_percent is None:
                        LOG.info("Waiting for the first CPU sample; mining remains paused")
                    elif target != last_target:
                        LOG.info("CPU %.1f%%; mining %s", cpu_percent, "enabled" if target else "paused")

                if target:
                    if not miner.is_running() and now >= next_start_at:
                        miner.start()
                        next_start_at = now + 5.0
                else:
                    if miner.is_running():
                        miner.stop()
                last_target = target
            except (ActivityUnavailable, OSError, RuntimeError, ValueError) as exc:
                LOG.error("Idle check or miner control failed; mining will be stopped: %s", exc)
                miner.stop()
                desktop_mining = False
                server_policy.reset()
                last_target = False
                next_start_at = time.monotonic() + 15.0

            time.sleep(config.poll_interval_seconds)
    finally:
        miner.stop()
        LOG.info("Controller stopped")
    return 0


def main() -> int:
    args = _parser().parse_args()
    try:
        config = load_config(args.config)
    except (TypeError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    return run(config)


if __name__ == "__main__":
    raise SystemExit(main())
