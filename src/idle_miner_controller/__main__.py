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
from .openrouter import OpenRouterAdvisor
from .policy import ServerPolicy
from .setup_wizard import configure


LOG = logging.getLogger("idle_miner_controller")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run XMRig only while a machine is idle")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Path to controller JSON config (default: ./config.json)",
    )
    parser.add_argument("--setup", action="store_true", help="Run the first-time setup wizard")
    parser.add_argument("--version", action="version", version=f"Idle Miner Controller {__version__}")
    return parser


def run(config: Config) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    miner = MinerProcess(config)
    advisor = OpenRouterAdvisor(
        config.openrouter_enabled,
        config.openrouter_model,
        config.openrouter_fallback_model,
        config.openrouter_api_key_env,
        config.openrouter_api_key_file,
        config.openrouter_min_interval_seconds,
    )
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
            cpu_percent: float | None = None
            idle_for: float | None = None
            safe_signal: bool | None = None
            reason = "idle_condition_not_met"
            try:
                if config.mode == "desktop":
                    idle_for = idle_seconds()
                    if idle_for >= config.idle_after_seconds:
                        desktop_mining = True
                        reason = "desktop_idle_timeout_reached"
                    else:
                        desktop_mining = False
                        reason = "desktop_input_recent"
                    target = desktop_mining
                    if target != last_target:
                        LOG.info("Desktop input idle for %.1fs; mining %s", idle_for, "enabled" if target else "paused")
                else:
                    cpu_percent = cpu_sampler.sample_percent()
                    if config.busy_url:
                        safe_signal = safe_to_mine(config.busy_url, config.busy_url_timeout_seconds)
                    target = server_policy.update(cpu_percent, safe_signal, now)
                    if cpu_percent is None:
                        reason = "waiting_for_cpu_sample"
                        LOG.info("Waiting for the first CPU sample; mining remains paused")
                    elif safe_signal is False:
                        reason = "demand_signal_busy_or_unavailable"
                    elif target:
                        reason = "server_idle_window_reached"
                    elif cpu_percent >= config.pause_above_cpu_percent:
                        reason = "cpu_above_pause_threshold"
                    else:
                        reason = "server_not_idle_long_enough"
                    if cpu_percent is not None and target != last_target:
                        LOG.info("CPU %.1f%%; mining %s", cpu_percent, "enabled" if target else "paused")

                if target:
                    if not miner.is_running() and now >= next_start_at:
                        miner.start()
                        next_start_at = now + 5.0
                else:
                    if miner.is_running():
                        miner.stop()
                actual_mining = miner.is_running()
                if actual_mining != last_target:
                    advisor.submit(
                        {
                            "mode": config.mode,
                            "miner_active": actual_mining,
                            "reason": reason,
                            "cpu_percent": round(cpu_percent, 1) if cpu_percent is not None else None,
                            "desktop_idle_seconds": round(idle_for, 1) if idle_for is not None else None,
                            "safe_to_mine_signal": safe_signal,
                        }
                    )
                last_target = actual_mining
            except (ActivityUnavailable, OSError, RuntimeError, ValueError) as exc:
                LOG.error("Idle check or miner control failed; mining will be stopped: %s", exc)
                was_active = last_target or miner.is_running()
                miner.stop()
                if was_active:
                    advisor.submit(
                        {
                            "mode": config.mode,
                            "miner_active": False,
                            "reason": "safety_check_or_control_error",
                        }
                    )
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
    if args.setup or not args.config.expanduser().exists():
        try:
            if not configure(args.config):
                return 1
            return 0
        except KeyboardInterrupt:
            print("Setup cancelled.", file=sys.stderr)
            return 130
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"Setup error: {exc}", file=sys.stderr)
            return 2
    try:
        config = load_config(args.config)
    except (TypeError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    return run(config)


if __name__ == "__main__":
    raise SystemExit(main())
