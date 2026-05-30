"""
agent.py - Manual agentic loop using the Claude API with tool use.

The loop:
  1. Send the user message (plus full conversation history) to Claude.
  2. Stream the response in real time (text + thinking blocks).
  3. When Claude requests tool calls, execute them all locally.
  4. Feed the tool results back and repeat until stop_reason == "end_turn".
"""

import io
import json
import sys

import anthropic
from tools import TOOL_SCHEMAS, execute_tool

# Force UTF-8 output on Windows terminals (cp1252 can't handle box chars)
if hasattr(sys.stdout, "buffer") and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

_client = anthropic.Anthropic()

_SYSTEM = (
    "You are a helpful AI assistant with access to real-time tools. "
    "When answering questions, use the available tools to fetch accurate data. "
    "Be concise in your final answers -- one clear paragraph unless the user asks for detail."
)

# ANSI colour helpers
_R = "\033[0m"   # reset
_B = "\033[1m"   # bold
_C = "\033[96m"  # cyan
_G = "\033[92m"  # green
_Y = "\033[93m"  # yellow
_D = "\033[2m"   # dim
_E = "\033[91m"  # red


def run_agent(
    user_message: str,
    *,
    verbose: bool = True,
    max_iterations: int = 10,
    show_thinking: bool = True,
) -> str:
    """
    Run a tool-using agent for a single user request.

    Args:
        user_message:   The user's question or task.
        verbose:        Print streaming output and tool call details.
        max_iterations: Safety cap on the number of model calls.
        show_thinking:  Display Claude's adaptive reasoning text.

    Returns:
        The assistant's final text response.
    """
    messages: list[dict] = [{"role": "user", "content": user_message}]

    if verbose:
        print(f"\n{_B}{'-' * 60}{_R}")
        print(f"{_C}USER{_R}: {user_message}")
        print(f"{_B}{'-' * 60}{_R}")

    final_text = ""

    for iteration in range(1, max_iterations + 1):

        # ── Stream one model call ─────────────────────────────────
        with _client.messages.stream(
            model="claude-opus-4-8",
            max_tokens=4096,
            thinking={
                "type": "adaptive",
                # "summarized" lets thinking text appear in stream;
                # default "omitted" on Opus 4.8 shows nothing
                "display": "summarized" if show_thinking else "omitted",
            },
            output_config={"effort": "high"},
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM,
                    # Cache the stable system prompt across turns to reduce cost
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=TOOL_SCHEMAS,
            messages=messages,
        ) as stream:

            if verbose:
                label = "ASSISTANT" if iteration == 1 else f"ASSISTANT (turn {iteration})"
                print(f"\n{_G}{label}{_R}: ", end="", flush=True)

            in_thinking = False
            for event in stream:
                if event.type == "content_block_start":
                    block = event.content_block
                    if block.type == "thinking":
                        in_thinking = True
                        if verbose and show_thinking:
                            print(f"\n{_D}[Thinking...]{_R}", flush=True)
                    elif block.type == "text":
                        in_thinking = False

                elif event.type == "content_block_delta":
                    delta = event.delta
                    if delta.type == "thinking_delta":
                        if verbose and show_thinking:
                            print(f"{_D}{delta.thinking}{_R}", end="", flush=True)
                    elif delta.type == "text_delta":
                        if verbose:
                            print(delta.text, end="", flush=True)

            if verbose:
                print()  # newline after stream ends

            response = stream.get_final_message()

        # ── Collect any text from this response ───────────────────
        for block in response.content:
            if block.type == "text":
                final_text = block.text

        # ── Done? ─────────────────────────────────────────────────
        if response.stop_reason == "end_turn":
            break

        if response.stop_reason != "tool_use":
            if verbose:
                print(f"{_Y}[Stopped: {response.stop_reason}]{_R}")
            break

        # ── Execute tool calls ────────────────────────────────────
        tool_blocks = [b for b in response.content if b.type == "tool_use"]
        if not tool_blocks:
            break

        # Append assistant's full response (with tool_use blocks intact)
        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tb in tool_blocks:
            if verbose:
                args_str = json.dumps(tb.input, separators=(", ", "="))
                print(f"\n{_Y}[TOOL]{_R} {_B}{tb.name}{_R}({args_str})")

            result_str = execute_tool(tb.name, tb.input)

            if verbose:
                preview = result_str if len(result_str) <= 450 else result_str[:447] + "..."
                print(f"{_D}  -> {preview}{_R}")

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tb.id,
                "content": result_str,
            })

        # Feed all results back as a single user turn
        messages.append({"role": "user", "content": tool_results})

    else:
        if verbose:
            print(f"{_E}[Warning: reached max_iterations={max_iterations}]{_R}")

    return final_text
