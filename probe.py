"""Check a packaged server without executing candidate code."""
import asyncio
from pathlib import Path
import sys

from smoke import connect


async def probe(path):
    async with connect(path) as call:
        task = await call("inspect_task")
        project = await call("list_runs",limit=1)
        if project["core"]!=task["core"]:
            raise ValueError("Core identity mismatch")
        print(task["core"],task["actions"],project["task_sha256"])


if __name__=="__main__":
    asyncio.run(probe(Path(sys.argv[1])))
