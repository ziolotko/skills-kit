"""The linters and checks of the project's packs, on the whole project."""
import pathlib

import scope as scopes
import tools as project_tools
from kit import Project
from steps import FAILED, NOT_RUN, PASSED, SHOWN_LINES, Step


def run(step: Step, project: Project, log: pathlib.Path) -> None:
    results = project_tools.run(project, scopes.all_files(project))
    log.write_text("".join(f"{result.summary}\n" + "".join(f"  {line}\n" for line in result.lines) for result in results))
    tools = project.tools()
    advice = [result for result in results if tools[result.name].get("advice")]
    strict = [result for result in results if result not in advice]
    broken = [result for result in strict if result.failure]
    failed = [result for result in strict if result.status]
    step.status = FAILED if failed else NOT_RUN if broken else PASSED
    for result in failed:
        step.said += [f"{result.name}: {line}" for line in result.lines[:SHOWN_LINES]] or [result.summary]
    step.said += [f"{result.name}: {result.failure}" for result in broken]
    for result in advice:
        if result.failure or result.status:
            step.said.append(f"advice, {result.name}: {result.failure or f'{len(result.lines)} lines to look at'}")
