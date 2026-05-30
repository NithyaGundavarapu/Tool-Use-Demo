"""
app.py - Streamlit web application for the Claude Tool-Use Demo.

Run with:
    streamlit run app.py
"""

import json
import os

import anthropic
import streamlit as st
from dotenv import load_dotenv

from tools import TOOL_SCHEMAS, execute_tool

load_dotenv()

# ─────────────────────────────────────────────
# Page config (must be first Streamlit call)
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="Claude Tool-Use Demo",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# Custom CSS
# ─────────────────────────────────────────────

st.markdown("""
<style>
    .tool-badge {
        display: inline-block;
        background: #1e3a5f;
        color: #7eb8f7;
        border-radius: 6px;
        padding: 2px 10px;
        font-size: 0.82em;
        font-family: monospace;
        margin-bottom: 4px;
    }
    .result-box {
        background: #0e1117;
        border-left: 3px solid #3d85c8;
        border-radius: 4px;
        padding: 8px 12px;
        font-size: 0.85em;
    }
    [data-testid="stChatMessage"] { padding: 8px 0; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# Session state init
# ─────────────────────────────────────────────

if "display_messages" not in st.session_state:
    st.session_state.display_messages = []   # what the user sees (text + tool details)

if "api_messages" not in st.session_state:
    st.session_state.api_messages = []       # raw history sent to Claude

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

SYSTEM_PROMPT = (
    "You are a helpful AI assistant with access to real-time tools. "
    "Always use the available tools to fetch accurate, up-to-date data before answering. "
    "Keep your final answer concise — one paragraph unless the user asks for detail."
)

DEMO_QUERIES = [
    "Weather in Tokyo vs London — which is nicer today?",
    "Stock prices for AAPL, NVDA, and TSLA",
    "Convert 5000 USD to EUR, GBP, JPY, and INR",
    "What time is it in New York, Tokyo, and Dubai?",
    "Calculate: compound interest on $10,000 at 7% for 10 years",
    "Search for 'AI trends 2024' and give me a summary",
    "Plan a trip: weather in Paris + convert 2000 USD to EUR",
    "Portfolio: AAPL, MSFT, GOOGL, AMZN — 10 shares each, total value?",
]

TOOLS_INFO = [
    ("🌤", "get_weather",          "Weather for any city"),
    ("🧮", "calculate",            "Safe math evaluator"),
    ("🔍", "web_search",           "Simulated web search"),
    ("📈", "get_stock_price",      "Stock market data"),
    ("💱", "convert_currency",     "FX across 10 currencies"),
    ("🕐", "get_current_datetime", "Time in any timezone"),
]

# ─────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🤖 Claude Tool-Use Demo")
    st.caption("Powered by **Claude Opus 4.8** · Adaptive Thinking")

    st.divider()
    st.markdown("### Available Tools")
    for emoji, name, desc in TOOLS_INFO:
        st.markdown(f"{emoji} **`{name}`**  \n{desc}")

    st.divider()
    st.markdown("### Quick Demos")
    for q in DEMO_QUERIES:
        if st.button(q, use_container_width=True, key=f"demo_{q[:20]}"):
            st.session_state.pending_query = q

    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        show_thinking = st.toggle("Show thinking", value=False)
    with col2:
        if st.button("Clear chat", use_container_width=True):
            st.session_state.display_messages = []
            st.session_state.api_messages = []
            st.rerun()

    st.divider()
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if api_key:
        st.success(f"API key: ...{api_key[-6:]}", icon="✅")
    else:
        st.error("No ANTHROPIC_API_KEY found in .env", icon="❌")

# ─────────────────────────────────────────────
# Main area header
# ─────────────────────────────────────────────

st.title("Claude Tool-Use Demo")
st.caption("Ask anything — Claude will call the right tools and give you a real answer.")

# ─────────────────────────────────────────────
# Render existing conversation
# ─────────────────────────────────────────────

for msg in st.session_state.display_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        if msg.get("tool_calls"):
            for tc in msg["tool_calls"]:
                with st.expander(f"🔧 Tool call: **{tc['name']}**"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.markdown("**Input:**")
                        st.json(tc["input"])
                    with c2:
                        st.markdown("**Result:**")
                        try:
                            st.json(json.loads(tc["result"]))
                        except Exception:
                            st.code(tc["result"])

# ─────────────────────────────────────────────
# Accept input (chat box or sidebar demo button)
# ─────────────────────────────────────────────

pending = st.session_state.pop("pending_query", None)
user_input = st.chat_input("Ask a question...") or pending

if not user_input:
    st.stop()

# ─────────────────────────────────────────────
# Show user bubble immediately
# ─────────────────────────────────────────────

with st.chat_message("user"):
    st.markdown(user_input)

st.session_state.display_messages.append({"role": "user", "content": user_input})
st.session_state.api_messages.append({"role": "user", "content": user_input})

# ─────────────────────────────────────────────
# Run the agentic loop
# ─────────────────────────────────────────────

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

# Working copies for this turn's loop
loop_messages = list(st.session_state.api_messages)

tool_calls_log = []
final_text = ""

with st.chat_message("assistant"):
    status = st.status("Claude is thinking...", expanded=False)
    text_area = st.empty()

    for iteration in range(10):
        status.update(label=f"Step {iteration + 1}: calling Claude...", state="running")

        try:
            response = client.messages.create(
                model="claude-opus-4-8",
                max_tokens=2048,
                thinking={
                    "type": "adaptive",
                    "display": "summarized" if show_thinking else "omitted",
                },
                output_config={"effort": "high"},
                system=[{
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }],
                tools=TOOL_SCHEMAS,
                messages=loop_messages,
            )
        except anthropic.AuthenticationError:
            status.update(label="Auth error — check your API key.", state="error")
            st.error("Invalid API key. Please check your .env file.")
            st.stop()
        except anthropic.APIConnectionError as e:
            status.update(label="Connection error.", state="error")
            st.error(f"Could not reach Anthropic API: {e}")
            st.stop()
        except Exception as e:
            status.update(label="API error.", state="error")
            st.error(f"Error: {e}")
            st.stop()

        # Show thinking if enabled
        if show_thinking:
            for block in response.content:
                if block.type == "thinking" and block.thinking:
                    with st.expander("💭 Claude's reasoning"):
                        st.markdown(block.thinking)

        # Collect text
        for block in response.content:
            if block.type == "text":
                final_text = block.text
                text_area.markdown(final_text)

        # Done?
        if response.stop_reason == "end_turn":
            status.update(label="Done!", state="complete", expanded=False)
            break

        if response.stop_reason != "tool_use":
            status.update(label=f"Stopped: {response.stop_reason}", state="complete")
            break

        # Execute tool calls
        tool_blocks = [b for b in response.content if b.type == "tool_use"]
        if not tool_blocks:
            break

        loop_messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tb in tool_blocks:
            status.update(label=f"Running tool: {tb.name}...", state="running")

            result_str = execute_tool(tb.name, tb.input)
            tool_calls_log.append({
                "name":   tb.name,
                "input":  tb.input,
                "result": result_str,
            })
            tool_results.append({
                "type":        "tool_result",
                "tool_use_id": tb.id,
                "content":     result_str,
            })

        loop_messages.append({"role": "user", "content": tool_results})

    # Show tool call detail cards below the answer
    for tc in tool_calls_log:
        with st.expander(f"🔧 Tool call: **{tc['name']}**"):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Input:**")
                st.json(tc["input"])
            with c2:
                st.markdown("**Result:**")
                try:
                    st.json(json.loads(tc["result"]))
                except Exception:
                    st.code(tc["result"])

# ─────────────────────────────────────────────
# Persist this turn to session state
# ─────────────────────────────────────────────

st.session_state.display_messages.append({
    "role":       "assistant",
    "content":    final_text,
    "tool_calls": tool_calls_log,
})

# Keep only the last 20 messages in API history to control costs
st.session_state.api_messages.append({"role": "assistant", "content": final_text})
if len(st.session_state.api_messages) > 20:
    st.session_state.api_messages = st.session_state.api_messages[-20:]
