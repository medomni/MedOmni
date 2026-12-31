"""A fixed agent for Harbor, with no model: it runs the task's own `solution/<mode>.sh`, as Harbor's oracle runs solve.sh.

Harbor loads this file by name, so it imports Harbor and nothing of MedOmni.
"""
from pathlib import Path

from harbor.agents.base import BaseAgent


class FixedAgent(BaseAgent):
    def __init__(self, logs_dir: Path, mode: str, **kwargs):
        super().__init__(logs_dir=logs_dir, **kwargs)
        self.mode = mode

    @staticmethod
    def name() -> str:
        return "medomni-fixed"

    def version(self) -> str:
        return "1"

    async def setup(self, environment) -> None:
        return

    async def run(self, instruction, environment, context) -> None:
        solution = Path(environment.environment_dir).parent / "solution"
        if not (solution / f"{self.mode}.sh").is_file():
            raise FileNotFoundError(f"the task has no solution/{self.mode}.sh")
        await environment.upload_dir(source_dir=solution, target_dir="/solution")
        done = await environment.exec(command=f"bash /solution/{self.mode}.sh > /logs/agent/fixed.txt 2>&1")
        if done.return_code:  # a fixed agent never fails by itself, so this is ours
            raise RuntimeError(f"solution/{self.mode}.sh ended with code {done.return_code}")
