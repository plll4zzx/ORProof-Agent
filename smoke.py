"""Run public fixtures against the generated or installed MCP transport."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TOOLS = {"check","run","prove","inspect_task","replay","read_run","compare_runs",
         "get_obligations","get_diagnostics","list_runs","project_notes"}


@asynccontextmanager
async def connect(path):
    cfg = json.loads(path.read_bytes())["mcpServers"]["orproof"]
    params = StdioServerParameters(command=cfg["command"], args=cfg["args"])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        assert {t.name for t in (await session.list_tools()).tools} == TOOLS

        async def call(name, reject=False, **args):
            start = time.monotonic()
            result = await session.call_tool(name,args)
            assert result.isError == reject, result.content
            if reject:
                print(name,"rejected",flush=True)
                return
            data = json.loads(result.content[0].text)
            print(name,data.get("id",""),data.get("transport",""),round(time.monotonic()-start,2),flush=True)
            return data
        yield call


async def smoke(path, mode):
    async with connect(path) as call:
        task = await call("inspect_task")
        source = task["example"]
        assert source, "Use a demo build"
        if mode == "proof":
            proof = await call("prove", program=source)
            assert proof["transport"]=="completed" and proof["audit"]=="accepted",proof
            assert proof["cli"]["objective"]==12 and proof["cli"]["family"]=="open"
            again = await call("replay",run_id=proof["id"])
            assert again.get("replay_matched"),again
            return
        if mode == "revision":
            header, body = source.split("procedure Count",1)
            program = "program v1\nimport math Support\nprocedure Count" + body
            helper = header.replace("program v1","math v1")
            base = await call("check", program=program, modules={"Support.orp":helper})
            assert base["transport"]=="completed",base
            changed = helper.replace("<= y + 1","<= y + 2")
            assert changed!=helper
            revision = await call("check", program=program, modules={"Support.orp":changed},
                                  previous=base["id"],parent=base["id"])
            assert revision["transport"]=="completed",revision
            comparison = await call("compare_runs",left=base["id"],right=revision["id"])
            assert comparison["right"]["changed"] and comparison["right"]["declarations"],comparison
            again = await call("replay",run_id=revision["id"])
            assert again.get("replay_matched"),again
            return
        checked = await call("check", program=source)
        executed = await call("run", program=source, parent=checked["id"])
        assert checked["transport"] == executed["transport"] == "completed", executed
        assert checked["cli"]["revision"] == executed["cli"]["revision"]
        assert checked["cli"]["task"] == executed["cli"]["task"]
        assert executed["cli"]["output"]["point"] == {"x":3,"y":6}
        assert executed["cli"]["family"] == "open"
        assert (await call("get_obligations",run_id=checked["id"]))["goals"]
        await call("project_notes",run_id=executed["id"],note="Public demo, fixed task only.")
        bad = await call("check", program="program v1\ninvalid syntax")
        assert bad["transport"] == "open", bad
        assert (await call("get_diagnostics",run_id=bad["id"]))["transport"]=="open"
        await call("replay", reject=True,run_id=bad["id"])
        await call("read_run", reject=True, run_id="../task.json")
        await call("check",reject=True,program=source,modules={"../a.orp":"bad"})
    async with connect(path) as call:
        assert executed["id"] in [r["id"] for r in (await call("list_runs"))["runs"]]
        history = await call("read_run",run_id=executed["id"])
        assert history["program"]==source and history["receipt"]["parent"]==checked["id"]
        assert (await call("project_notes",run_id=executed["id"]))["notes"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("--mode",choices=("basic","proof","revision"),default="basic")
    args = parser.parse_args()
    asyncio.run(smoke(args.config,args.mode))
    print("MCP smoke OK")
