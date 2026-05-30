"""
main.py - Interactive CLI for the Tool-Use Demo.

Usage:
    python main.py                          # interactive menu
    python main.py --all                    # run all preset demos
    python main.py --query "your question"  # single query
"""

import io
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# Force UTF-8 output on Windows
if hasattr(sys.stdout, "buffer") and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ANSI colours
_B = "\033[1m"   # bold
_C = "\033[96m"  # cyan
_G = "\033[92m"  # green
_Y = "\033[93m"  # yellow
_R = "\033[0m"   # reset


# ──────────────────────────────────────────────
# Preset demo queries
# ──────────────────────────────────────────────

DEMOS = [
    {
        "title": "Weather Comparison",
        "query": "What's the current weather in Tokyo and London? Compare the two cities.",
    },
    {
        "title": "Compound Interest Calculator",
        "query": (
            "Calculate compound interest: I invest $10,000 at 7% annual rate for 10 years. "
            "Formula: A = P * (1 + r)^t. Also, what is sqrt(10000) and log10(1000000)?"
        ),
    },
    {
        "title": "Stock Market Check",
        "query": (
            "Check the current stock prices for Apple (AAPL), NVIDIA (NVDA), and Tesla (TSLA). "
            "Which one has the best performance today?"
        ),
    },
    {
        "title": "Multi-Currency Conversion",
        "query": "I have 5000 USD. Convert it to EUR, GBP, JPY, and INR. Show all four.",
    },
    {
        "title": "World Clock",
        "query": (
            "What time is it right now in Tokyo, London, and New York? "
            "Tell me which cities are AM and which are PM."
        ),
    },
    {
        "title": "Research + Math",
        "query": (
            "Search for 'machine learning applications in healthcare'. "
            "Also calculate: if a hospital has 500 patients and reduces readmission by 15%, "
            "how many fewer readmissions? (500 * 0.15)"
        ),
    },
    {
        "title": "Travel Planning (Multi-Tool)",
        "query": (
            "I am planning a trip. Check the weather in Paris and Sydney. "
            "Convert 2000 USD to EUR and to AUD. "
            "Tell me the current time in both cities. "
            "Summarise which destination looks better weather-wise."
        ),
    },
    {
        "title": "Portfolio Snapshot",
        "query": (
            "Check stock prices for AAPL, MSFT, GOOGL, and AMZN. "
            "If I own 10 shares of each, calculate the total value per position."
        ),
    },
]


# ──────────────────────────────────────────────
# UI helpers
# ──────────────────────────────────────────────

def _banner() -> None:
    print(f"\n{_B}{'=' * 60}{_R}")
    print(f"{_B}{_C}  *** CLAUDE TOOL-USE DEMO ***{_R}")
    print(f"  Model  : Claude Opus 4.8")
    print(f"  Extras : Adaptive Thinking  |  Prompt Caching  |  Streaming")
    print(f"{_B}{'=' * 60}{_R}")


def _tool_list() -> None:
    tools = [
        ("get_weather",          "Current weather for any city"),
        ("calculate",            "Safe math expression evaluator"),
        ("web_search",           "Simulated web search with snippets"),
        ("get_stock_price",      "Stock market data (10 tickers)"),
        ("convert_currency",     "FX conversion across 10 currencies"),
        ("get_current_datetime", "Current time in any IANA timezone"),
    ]
    print(f"\n{_B}Available tools:{_R}")
    for name, desc in tools:
        print(f"  {_Y}*{_R} {_B}{name}{_R} - {desc}")


def _menu() -> None:
    print(f"\n{_B}Preset demos:{_R}")
    for i, demo in enumerate(DEMOS, 1):
        print(f"  [{i}] {demo['title']}")
    print(f"  [c] Enter a custom query")
    print(f"  [q] Quit")


# ──────────────────────────────────────────────
# Entry points
# ──────────────────────────────────────────────

def run_interactive() -> None:
    from agent import run_agent

    _banner()
    _tool_list()

    while True:
        _menu()
        choice = input(f"\n{_B}Your choice:{_R} ").strip().lower()

        if choice == "q":
            print("\nGoodbye!")
            break

        elif choice == "c":
            query = input("Enter your query: ").strip()
            if query:
                run_agent(query, verbose=True)
            else:
                print("Empty query - please try again.")

        elif choice.isdigit() and 1 <= int(choice) <= len(DEMOS):
            demo = DEMOS[int(choice) - 1]
            print(f"\n{_B}Running:{_R} {demo['title']}")
            run_agent(demo["query"], verbose=True)
            input(f"\n{_Y}[Press Enter to continue]{_R}")

        else:
            print("Invalid choice. Please try again.")


def run_all_demos() -> None:
    from agent import run_agent

    _banner()
    total = len(DEMOS)

    for i, demo in enumerate(DEMOS, 1):
        print(f"\n{_B}{'-' * 60}{_R}")
        print(f"{_B}Demo {i}/{total}:{_R} {demo['title']}")
        print(f"{_B}{'-' * 60}{_R}")
        run_agent(demo["query"], verbose=True)

        if i < total:
            input(f"\n{_Y}[Press Enter for next demo]{_R}")

    print(f"\n{_G}[OK] All {total} demos completed!{_R}\n")


def run_single_query(query: str) -> None:
    from agent import run_agent

    _banner()
    run_agent(query, verbose=True)


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main() -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        print(
            f"{_B}Error:{_R} ANTHROPIC_API_KEY is not set.\n"
            "  Copy .env.example to .env and add your key, or run:\n"
            "    export ANTHROPIC_API_KEY='sk-ant-...'"
        )
        sys.exit(1)

    args = sys.argv[1:]

    if "--all" in args:
        run_all_demos()
    elif "--query" in args:
        idx = args.index("--query")
        if idx + 1 < len(args):
            run_single_query(args[idx + 1])
        else:
            print("Error: --query requires a string argument.")
            sys.exit(1)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
