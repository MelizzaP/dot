import asyncio
import json
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from mcp import types
from mcp.server import Server, ServerRequestContext
from mcp.server.stdio import stdio_server
from pydantic import ValidationError

from .day import decide, scope
from .models import Model, Profile, Request


class PlanArgs(Model):
    request: Request


def validation_message(error: ValidationError) -> str:
    first = error.errors(include_input=False)[0]
    path = ".".join(map(str, first["loc"]))
    return f"{path}: {first['msg']}" if path else first["msg"]


def load_profile(path: Path) -> Profile:
    try:
        with path.open("rb") as stream:
            return Profile.model_validate(tomllib.load(stream))
    except FileNotFoundError:
        if path.name == "work.toml":
            return Profile()
        raise ValueError(f"Missing {path.name}") from None
    except ValidationError as exc:
        location = exc.errors(include_input=False)[0]["loc"]
        problem = f"Check {location[0]}." if location else validation_message(exc)
        raise ValueError(f"Invalid {path.name}. {problem}") from None
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        raise ValueError(f"Cannot read {path.name} as TOML") from None


async def list_tools(
    ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
) -> types.ListToolsResult:
    hints = types.ToolAnnotations(read_only_hint=True, open_world_hint=False)
    return types.ListToolsResult(
        tools=[
            types.Tool(
                name="scope",
                description="Get local work hours, host time and configured source IDs.",
                input_schema=Model.model_json_schema(),
                annotations=hints,
            ),
            types.Tool(
                name="plan",
                description="Plan from normalized facts and the last handoff. "
                "Use offset timestamps. Set first_today only on explicit confirmation. "
                "A child sets child=true.",
                input_schema=PlanArgs.model_json_schema(),
                annotations=hints,
            ),
        ]
    )


async def serve(path: Path, clock: Callable[[], datetime]) -> None:
    async def call_tool(
        ctx: ServerRequestContext, params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        try:
            profile = load_profile(path)
            args = params.arguments or {}
            if params.name == "scope":
                Model.model_validate(args)
                day = scope(profile, clock())
                data = day.model_dump(mode="json", exclude_none=True)
            elif params.name == "plan":
                request = PlanArgs.model_validate(args).request
                result = decide(profile, clock(), request)
                data = result.model_dump(
                    mode="json", exclude_none=True, exclude={"handoff"}
                )
                if result.handoff:
                    data["handoff"] = result.handoff.model_dump(
                        mode="json", exclude_defaults=True
                    )
            else:
                raise ValueError("Unknown tool")
        except ValueError as exc:
            message = (
                validation_message(exc)
                if isinstance(exc, ValidationError)
                else str(exc)
            )
            return types.CallToolResult(
                content=[types.TextContent(text=message)], is_error=True
            )
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        return types.CallToolResult(
            content=[types.TextContent(text=text)], structured_content=data
        )

    server = Server("workday", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve(Path("work.toml"), lambda: datetime.now(UTC)))
