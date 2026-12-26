"""Public program-family tests through real MCP sessions."""
import argparse
import asyncio
import json
from pathlib import Path
import zipfile

from smoke import connect


async def exercise(config, proofs):
    async with connect(config) as call:
        task = await call("inspect_task")
        assert task["mode"]=="family" and task["task"]["contract"]["scope"]=="family"
        program = task["example"]
        assert program and task["task"]["data"]=={"capacity":2}
        if proofs:
            result = await call("prove",program=program)
            assert result["transport"]=="completed" and result["family"]=="proved",result
            assert result["cli"]["status"]=="family_checked" and result["native_refinement"]=="open"
            assert result["program_theorem"]=="proved" and result["boundary"]["runtime_refinement"]=="open"
            stored = await call("read_run",run_id=result["id"])
            assert stored["report"]["family"]=="proved"
            replay = await call("replay",run_id=result["id"])
            assert replay.get("replay_matched"),replay
            host = Path(json.loads(config.read_bytes())["mcpServers"]["orproof"]["args"][-1])
            with zipfile.ZipFile(host.parent/"snapshot.zip") as src:
                bad = src.read("examples/program/obligations/guard.orp").decode()
            failure = await call("prove",program=bad,parent=result["id"])
            assert failure["transport"]=="open",failure
            issues = await call("get_diagnostics",run_id=failure["id"])
            witness = issues["witnesses"][0]
            assert witness["input"]=={"capacity":2} and witness["location"]["line"]==7
            assert witness["diagnostic"]["code"]=="E_NO_ACTION"
            await call("replay",run_id=failure["id"],reject=True)
        else:
            check = await call("check",program=program)
            assert check["transport"]=="completed",check
            run = await call("run",program=program,parent=check["id"])
            assert run["transport"]=="completed" and run["scope"]=="sample instance",run
            assert run["cli"]["family"]=="open" and run["cli"]["revision"]==check["cli"]["revision"]
            assert run["cli"]["output"]["point"]=={"x":1},run
            again = await call("replay",run_id=run["id"])
            assert again.get("replay_matched"),again


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("--proofs",action="store_true")
    opts = parser.parse_args()
    asyncio.run(exercise(opts.config,opts.proofs))
    print("Family MCP smoke OK")
