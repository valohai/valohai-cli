from __future__ import annotations

import contextlib
from collections.abc import Sequence
from typing import Any

import click

from valohai_cli.ctx import get_project
from valohai_cli.exceptions import NoProject
from valohai_cli.messages import info
from valohai_cli.models.project import Project
from valohai_cli.utils import get_project_directory, parse_environment_variable_strings
from valohai_cli.utils.cli_utils import TIME_LIMIT, PriorityHackCommand, priority_option
from valohai_cli.utils.commits import create_or_resolve_commit

from .dynamic_run_command import RunCommand
from .utils import match_step

run_epilog = (
    "More detailed help (e.g. how to define parameters and inputs) is available when you have "
    "defined which step to run. For instance, if you have a step called Extract, "
    'try running "vh exec run Extract --help". (This is denoted by STEP-OPTIONS... in the usage.)'
)


EMPTY_DICT_PLACEHOLDER = object()
EMPTY_LIST_PLACEHOLDER = object()


@click.command(
    cls=PriorityHackCommand,
    context_settings={"ignore_unknown_options": True},
    add_help_option=False,
    epilog=run_epilog,
)
@click.argument("step_name", required=False, metavar="STEP-NAME")
@click.option(
    "--commit",
    "-c",
    default=None,
    metavar="SHA",
    help="The commit to use. Defaults to the current HEAD.",
)
@click.option(
    "--environment",
    "-e",
    default=None,
    help='The environment UUID or slug to use (see "vh environments")',
)
@click.option(
    "--environment-variable-groups",
    "environment_variable_groups",
    multiple=True,
    default=None,
    help="Add environment variable group UUIDs or names.",
)
@click.option(
    "--image",
    "-i",
    default=None,
    help="Override the Docker image specified in the step.",
)
@click.option(
    "--title",
    "-t",
    default=None,
    help="Title of the execution.",
)
@click.option(
    "--watch",
    "-w",
    is_flag=True,
    help='Start "exec watch"ing the execution after it starts.',
)
@click.option(
    "--open-browser",
    is_flag=True,
    help="Open default web browser to execution page after it starts.",
)
@click.option(
    "--var",
    "-v",
    "environment_variables",
    multiple=True,
    help="Add environment variable (NAME=VALUE). May be repeated.",
)
@click.option(
    "--tag",
    "tags",
    multiple=True,
    help="Tag the execution. May be repeated.",
)
@click.option(
    "--sync",
    "-s",
    "download_directory",
    type=click.Path(file_okay=False),
    help="Download execution outputs to DIRECTORY.",
    default=None,
)
@click.option(
    "--adhoc",
    "-a",
    is_flag=True,
    help="Upload the current state of the working directory, then run it as an ad-hoc execution.",
)
@click.option(
    "--git-packaging/--no-git-packaging",
    "-g/-G",
    default=True,
    is_flag=True,
    help="When creating ad-hoc tasks, whether to allow using Git for packaging directory contents.",
)
@click.option(
    "--include-untracked/--no-include-untracked",
    default=True,
    is_flag=True,
    help="When packaging with Git, whether to include untracked (but not ignored) files.",
)
@click.option(
    "--validate-adhoc/--no-validate-adhoc",
    help="Enable or disable validation of adhoc packaged code, on by default",
    default=True,
)
@click.option(
    "--yaml",
    default=None,
    help="The path to the configuration YAML (valohai.yaml) file to use.",
)
@click.option(
    "--debug-port",
    type=int,
    help="Configure the port for remote debugging the execution via SSH after it starts.",
)
@click.option(
    "--debug-key-file",
    type=click.Path(file_okay=True, readable=True, writable=False),
    help="Path to a public SSH key file for remote debugging the execution after it starts.",
)
@click.option(
    "--ssh",
    is_flag=True,
    help="Start ssh remote connection for debugging the execution after it starts.",
)
@click.option(
    "--autorestart/--no-autorestart",
    help="Enable Automatic Restart on Spot Instance Interruption",
)
@click.option(
    "--time-limit",
    "time_limit",
    default=None,
    type=TIME_LIMIT,
    help="Wall-clock time limit for the execution, e.g. 3600 (seconds) or 1h30m. "
    "Overrides the time limit defined for the step in valohai.yaml.",
)
@priority_option
@click.option(
    "--k8s-cpu-min",
    help="Kubernetes only. CPU resource request",
    type=float,
)
@click.option(
    "--k8s-memory-min",
    help="Kubernetes only. Memory resource request. Unit is binary megabytes (Mi)",
    type=int,
)
@click.option(
    "--k8s-cpu-max",
    help="Kubernetes only. CPU resource request",
    type=float,
)
@click.option(
    "--k8s-memory-max",
    help="Kubernetes only. Memory resource request. Unit is binary megabytes (Mi)",
    type=int,
)
@click.option(
    "--k8s-device",
    "k8s_devices",
    multiple=True,
    help="Kubernetes only. Custom device claim. Format: NAME=VALUE. May be repeated for multiple limits.",
)
@click.option(
    "--k8s-device-none",
    is_flag=True,
    help="Kubernetes only. Request no device claims, not even if there is a default",
)
@click.option(
    "--k8s-preset",
    default=None,
    help="Kubernetes only. Custom runtime config preset UUID or slug. (Requires also --environment)",
)
@click.option(
    "--k8s-cache-volume",
    "k8s_cache_volumes",
    multiple=True,
    help="Kubernetes only. PVC name for cache volume. May be repeated.",
)
@click.option(
    "--k8s-cache-volume-none",
    is_flag=True,
    help="Kubernetes only. Request no cache volumes, not even if there is a default",
)
@click.argument(
    "args",
    nargs=-1,
    type=click.UNPROCESSED,
    metavar="STEP-OPTIONS...",
)
@click.pass_context
def run(
    ctx: click.Context,
    *,
    adhoc: bool,
    git_packaging: bool = True,
    include_untracked: bool = True,
    args: list[str],
    commit: str | None,
    yaml: str | None,
    download_directory: str | None,
    environment: str | None,
    environment_variables: list[str],
    environment_variable_groups: list[str] | None,
    image: str | None,
    step_name: str | None,
    tags: list[str],
    title: str | None,
    validate_adhoc: bool,
    watch: bool,
    open_browser: bool,
    debug_port: int,
    debug_key_file: str | None,
    autorestart: bool,
    time_limit: int | None,
    priority: int | None,
    k8s_cpu_min: float | None,
    k8s_memory_min: int | None,
    k8s_cpu_max: float | None,
    k8s_memory_max: int | None,
    k8s_devices: list[str],
    k8s_device_none: bool,
    k8s_preset: str | None,
    k8s_cache_volumes: list[str],
    k8s_cache_volume_none: bool,
    ssh: bool = False,
) -> Any:
    """
    Start an execution of a step.
    """
    # Having to explicitly compare to `--help` is slightly weird, but it's because of the nested command thing.
    if _handle_help_if_requested(ctx, step_name=step_name, args=args, commit=commit, yaml=yaml):
        ctx.exit()
        return
    assert step_name is not None

    project = get_project(require=True)
    project.refresh_details()

    if sum([watch, download_directory is not None, ssh]) > 1:
        raise click.UsageError("Only one of --watch, --sync or --ssh can be set.")

    if not commit and project.is_remote:
        # For remote projects, we need to resolve early.
        commit = project.resolve_commits()[0]["identifier"]
        info(f"Using remote project {project.name}'s newest commit {commit}")

    # We need to pass commit=None when adhoc=True to `get_config`, but
    # the further steps do need the real commit identifier from remote,
    # so this is done before `commit` is mangled by `create_adhoc_commit`.
    config = project.get_config(commit_identifier=commit, yaml_path=yaml)
    matched_step = match_step(config, step_name)
    step = config.steps[matched_step]

    commit = create_or_resolve_commit(
        project,
        commit=commit,
        adhoc=adhoc,
        allow_git_packaging=git_packaging,
        include_untracked=include_untracked,
        validate_adhoc_commit=validate_adhoc,
        yaml_path=yaml,
    )

    runtime_config = {}  # type: dict[str, Any]

    if bool(debug_port) ^ bool(debug_key_file):
        raise click.UsageError(
            "Both or neither of --debug-port and --debug-key-file must be set.",
        )
    if debug_port and debug_key_file:
        with open(debug_key_file) as file:
            key = file.read().strip()
            if not key.startswith(("ssh", "ecdsa-sha2-")):
                raise click.UsageError(
                    f"The public key read from {debug_key_file} "
                    f"does not seem valid (it should start with `ssh` or `ecdsa-sha2-`)",
                )
        runtime_config["remote_debug"] = {
            "debug_port": debug_port,
            "debug_key": key,
        }

    if autorestart:
        runtime_config["autorestart"] = autorestart

    if time_limit is None and step.time_limit:  # Fall back to the step's YAML time limit
        time_limit = int(step.time_limit.total_seconds())

    validate_kubernetes_option_exclusivity(
        k8s_devices=k8s_devices,
        k8s_device_none=k8s_device_none,
        k8s_cache_volumes=k8s_cache_volumes,
        k8s_cache_volume_none=k8s_cache_volume_none,
    )

    kubernetes_dict = recursive_compact_kubernetes_dict({
        "containers": {
            "workload": {
                "resources": {
                    "requests": {
                        "cpu": k8s_cpu_min or step.resources.cpu.min,
                        "memory": k8s_memory_min or step.resources.memory.min,
                    },
                    "limits": {
                        "cpu": k8s_cpu_max or step.resources.cpu.max,
                        "memory": k8s_memory_max or step.resources.memory.max,
                        "devices": resolve_k8s_devices(
                            k8s_devices,
                            k8s_device_none,
                            step.resources.devices.devices,
                        ),
                    },
                },
            },
        },
        "cache_volumes": resolve_k8s_cache_volumes(
            k8s_cache_volumes,
            k8s_cache_volume_none,
            step.cache_volumes,
        ),
    })
    if kubernetes_dict:
        runtime_config["kubernetes"] = kubernetes_dict

    rc = RunCommand(
        project=project,
        step=step,
        commit=commit,
        environment=environment,
        open_browser=open_browser,
        watch=watch,
        download_directory=download_directory,
        image=image,
        title=title,
        environment_variables=parse_environment_variable_strings(environment_variables),
        environment_variable_groups=environment_variable_groups,
        tags=tags,
        runtime_config=runtime_config,
        runtime_config_preset=k8s_preset,
        ssh=ssh,
        priority=priority,
        time_limit=time_limit,
    )
    with rc.make_context(rc.name, list(args), parent=ctx) as child_ctx:
        return rc.invoke(child_ctx)


def _handle_help_if_requested(
    ctx: click.Context,
    *,
    step_name: str | None,
    args: Sequence[str],
    commit: str | None,
    yaml: str | None,
) -> bool:
    if step_name == "--help" or not step_name:
        click.echo(ctx.get_help(), color=ctx.color)
        print_step_list(ctx, commit)
        return True
    args_before_sep = args[: args.index("--")] if "--" in args else args
    if any(arg in ctx.help_option_names for arg in args_before_sep):
        print_step_help(ctx, step_name=step_name, commit=commit, yaml=yaml)
        return True
    return False


def print_step_help(
    ctx: click.Context,
    *,
    step_name: str,
    commit: str | None,
    yaml: str | None,
) -> None:
    linked_project = get_project(require=False)
    if linked_project is not None:
        project = linked_project
        if not commit and project.is_remote:
            commit = project.resolve_commits()[0]["identifier"]
            info(f"Using remote project {project.name}'s newest commit {commit}")
        config = project.get_config(commit_identifier=commit, yaml_path=yaml)
    else:
        used_yaml = yaml or "valohai.yaml"
        info(f"No project is linked; reading step configuration from {used_yaml}.")
        project = Project(data={"id": "", "name": ""}, directory=get_project_directory())
        try:
            config = project.get_config(commit_identifier=commit, yaml_path=used_yaml)
        except FileNotFoundError as exc:
            raise NoProject(
                f"No project is linked to {project.directory} and {used_yaml} was not found.",
            ) from exc

    matched_step = match_step(config, step_name)
    step = config.steps[matched_step]
    rc = RunCommand(project=project, step=step, commit=commit or "")
    with rc.make_context(rc.name, [], parent=ctx) as child_ctx:
        click.echo(child_ctx.get_help(), color=child_ctx.color)
    if linked_project is None:
        info("To link a project to this directory, run `vh project link`.")


def print_step_list(ctx: click.Context, commit: str | None) -> None:
    with contextlib.suppress(Exception):  # If we fail to extract the step list, it's not that big of a deal.
        config = get_project(require=True).get_config(commit_identifier=commit)
        if config.steps:
            click.secho("\nThese steps are available in the selected commit:\n", color=ctx.color, bold=True)
            for step in sorted(config.steps):
                click.echo(f"   * {step}", color=ctx.color)


def validate_kubernetes_option_exclusivity(
    *,
    k8s_devices: list[str],
    k8s_device_none: bool,
    k8s_cache_volumes: list[str],
    k8s_cache_volume_none: bool,
) -> None:
    if k8s_devices and k8s_device_none:
        raise click.UsageError(
            "--k8s-device=(...) and --k8s-device-none cannot be used together. "
            "Using --k8s-device=(...) will discard all Kubernetes device default values on its own.",
        )
    if k8s_cache_volumes and k8s_cache_volume_none:
        raise click.UsageError(
            "--k8s-cache-volume=(...) and --k8s-cache-volume-none cannot be used together. "
            "Using --k8s-cache-volume=(...) will discard all cache volume default values on its own.",
        )


def resolve_k8s_devices(
    k8s_devices: list[str],
    k8s_device_none: bool,
    step_devices: dict | None,
) -> dict | object:
    if k8s_devices:
        return parse_environment_variable_strings(k8s_devices, coerce=int)
    if k8s_device_none:
        return EMPTY_DICT_PLACEHOLDER
    if step_devices == {}:
        return EMPTY_DICT_PLACEHOLDER
    return step_devices


def resolve_k8s_cache_volumes(
    k8s_cache_volumes: list[str],
    k8s_cache_volume_none: bool,
    step_cache_volumes: list[str] | None,
) -> list[dict[str, str]] | object:
    if k8s_cache_volumes:
        return [{"pvc_name": pvc_name} for pvc_name in k8s_cache_volumes]
    if k8s_cache_volume_none:
        return EMPTY_LIST_PLACEHOLDER
    if step_cache_volumes:
        return [{"pvc_name": pvc_name} for pvc_name in step_cache_volumes]
    return []


def recursive_compact_kubernetes_dict(dct: dict) -> dict:
    ret: dict = {}
    for key, value in dct.items():
        if isinstance(value, dict):
            value = recursive_compact_kubernetes_dict(value)
        if value is EMPTY_DICT_PLACEHOLDER:
            ret[key] = {}
        elif value is EMPTY_LIST_PLACEHOLDER:
            ret[key] = []
        elif key and value not in [None, {}, []]:
            ret[key] = value
    return ret
