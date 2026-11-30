"""Isolate an Ocean package and bound the native engine's lifetime."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from contextlib import contextmanager
from pathlib import Path


def cli(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--package-root",
        type=Path,
        required=True,
        help="Ocean directory containing config.json and Windows/",
    )
    parser.add_argument("--output", type=Path, required=True, help="JSON report to write")
    parser.add_argument("--scratch-dir", type=Path, help="Parent for a temporary full package copy")
    parser.add_argument("--timeout", type=float, default=600, help="Worker timeout in seconds")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    return parser


def package_config(package):
    return json.loads((package / "config.json").read_text(encoding="utf-8-sig"))


def package_binary(package, config):
    binary = (package / config["path"]).with_suffix(".exe")
    if config["name"] != "Ocean" or config["version"] != "2.3.0" or not binary.is_file():
        raise ValueError("Expected a Windows Ocean 2.3.0 package containing the configured executable")
    if not binary.resolve().is_relative_to(package.resolve()):
        raise ValueError("The executable must be inside the supplied package")
    return binary


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check(report, name, passed, **details):
    report["checks"][name] = {"passed": bool(passed), **details}
    print(f"{'PASS' if passed else 'FAIL'} {name}", flush=True)


@contextmanager
def engine(package, scenario, report, report_path):
    from holoocean.environments import HoloOceanEnvironment

    config = package_config(package)
    world = next(world for world in config["worlds"] if world["name"] == scenario["world"])
    scenario = {key: world[key] for key in ("env_min", "env_max") if key in world} | scenario
    session = str(uuid.uuid4())
    env = HoloOceanEnvironment.__new__(HoloOceanEnvironment)
    try:
        env.__init__(
            scenario=scenario,
            binary_path=str(package_binary(package, config)),
            uuid=session,
            pre_start_steps=world["pre_start_steps"],
            show_viewport=False,
            frames_per_sec=False,
            window_size=(128, 128),
        )
        process = env._world_process
        identity = {"world": scenario["world"], "uuid": session, "pid": process.pid}
        report["engines"].append(identity)
        print(f"Engine PID {process.pid}, world {scenario['world']}", flush=True)
        yield env
        write_report(report_path, report)
    finally:
        env.__on_exit__()
        if hasattr(env, "_world_process"):
            print(f"Stopped engine PID {env._world_process.pid}", flush=True)


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
    temporary.replace(path)


@contextmanager
def scratch_directory(parent):
    directory = tempfile.TemporaryDirectory(prefix="holo-validation-", dir=parent)
    try:
        yield Path(directory.name)
    finally:
        for _ in range(8):
            try:
                directory.cleanup()
                break
            except PermissionError:
                time.sleep(0.5)
        else:
            directory.cleanup()


def run_worker(command, cwd, environment, timeout):
    import win32api
    import win32con
    import win32job

    job = win32job.CreateJobObject(None, "")
    worker = None
    try:
        limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
        worker = subprocess.Popen(command, cwd=cwd, env=environment, stdin=subprocess.PIPE, bufsize=0)
        handle = win32api.OpenProcess(
            win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, worker.pid
        )
        try:
            win32job.AssignProcessToJobObject(job, handle)
        finally:
            handle.Close()
        # The worker cannot launch an engine until the supervisor owns its process tree.
        worker.stdin.write(b"G")
        worker.stdin.close()
        result = worker.wait(timeout=timeout)
        return result, f"worker exit code {result}"
    except subprocess.TimeoutExpired:
        return 1, f"worker timed out after {timeout:g} seconds"
    finally:
        job.Close()
        if worker is not None:
            worker.stdin.close()
            try:
                worker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(timeout=10)


def run_validation(args, validate, extra_args=()):
    args.package_root = args.package_root.resolve()
    args.output = args.output.resolve()
    if args.worker:
        if sys.stdin.buffer.read(1) != b"G":
            return 1
        report = {
            "validation": Path(sys.argv[0]).stem,
            "python_version": sys.version.split()[0],
            "engines": [],
            "checks": {},
        }
        try:
            config = package_config(args.package_root)
            report["engine_sha256"] = sha256(package_binary(args.package_root, config))
            report["package_version"] = config["version"]
            validate(args, report)
        except Exception:  # noqa: BLE001 - preserve completed checks on a worker failure.
            report["error"] = traceback.format_exc()
            print(report["error"], file=sys.stderr, flush=True)
        report["all_passed"] = (
            "error" not in report
            and bool(report["checks"])
            and all(result["passed"] for result in report["checks"].values())
        )
        write_report(args.output, report)
        return 0 if report["all_passed"] else 1

    if os.name != "nt":
        raise SystemExit("These engine tests require a Windows Ocean package")
    if args.timeout <= 0:
        raise SystemExit("--timeout must be positive")
    package_binary(args.package_root, package_config(args.package_root))
    scratch = args.scratch_dir.resolve() if args.scratch_dir else Path(tempfile.gettempdir()).resolve()
    if scratch.is_relative_to(args.package_root) or args.output.is_relative_to(args.package_root):
        raise SystemExit("Scratch and report paths must be outside the Ocean package")
    scratch.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with scratch_directory(scratch) as tmp:
        package = tmp / "Ocean"
        shutil.copytree(
            args.package_root, package, ignore=shutil.ignore_patterns("Octrees", "Saved", "*.pdb")
        )
        temp = tmp / "temp"
        temp.mkdir()
        report = tmp / "report.json"
        environment = os.environ | {
            "TEMP": str(temp),
            "TMP": str(temp),
            "HOLODECKPATH": str(tmp),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONFAULTHANDLER": "1",
        }
        if "PYTHONPATH" in environment:
            environment["PYTHONPATH"] = os.pathsep.join(
                os.path.abspath(path) for path in environment["PYTHONPATH"].split(os.pathsep)
            )
        command = [
            sys.executable,
            str(Path(sys.argv[0]).resolve()),
            "--worker",
            "--package-root",
            str(package),
            "--output",
            str(report),
            *extra_args,
        ]
        result, status = run_worker(command, tmp, environment, args.timeout)
        if report.is_file():
            data = json.loads(report.read_text(encoding="utf-8"))
            if "all_passed" not in data:
                data["all_passed"] = False
                data["error"] = f"Validation ended after a checkpoint ({status})."
            elif data["all_passed"] and result:
                data["all_passed"] = False
                data["error"] = f"Validation worker failed after saving its report ({status})."
        else:
            data = {
                "all_passed": False,
                "error": f"Validation ended without a report ({status}).",
            }
        if data.get("error"):
            print(data["error"], file=sys.stderr, flush=True)
        data["wall_seconds"] = round(time.monotonic() - started, 3)
        write_report(args.output, data)
        return result if data["all_passed"] else 1
