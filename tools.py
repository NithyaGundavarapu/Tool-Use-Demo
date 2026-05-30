"""
tools.py — Tool definitions and implementations for the Tool-Use Demo.

Each tool has:
  1. A JSON schema entry in TOOL_SCHEMAS (used by the Claude API)
  2. A Python implementation function
  3. A dispatch entry in execute_tool()
"""

import json
import math
import random
from datetime import datetime, timezone as dt_timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    HAS_ZONEINFO = True
except ImportError:
    HAS_ZONEINFO = False


# ─────────────────────────────────────────────
# Tool JSON Schemas (passed to Claude API)
# ─────────────────────────────────────────────

TOOL_SCHEMAS = [
    {
        "name": "get_weather",
        "description": (
            "Get the current weather for a city. "
            "Returns temperature, conditions, humidity, wind speed, and feels-like temperature."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city name, e.g. 'London', 'Tokyo', 'New York'"
                },
                "unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "Temperature unit. Default: celsius"
                }
            },
            "required": ["city"]
        }
    },
    {
        "name": "calculate",
        "description": (
            "Evaluate a mathematical expression and return the result. "
            "Supports arithmetic (+, -, *, /, **), and math functions: "
            "sqrt, log, log2, log10, sin, cos, tan, abs, round, floor, ceil, factorial, pi, e."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": (
                        "Mathematical expression to evaluate. "
                        "Examples: '2 ** 10', 'sqrt(144)', '(15 * 8) / 3', 'sin(pi / 2)'"
                    )
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "web_search",
        "description": (
            "Search for information on a topic and return a list of relevant results "
            "with titles, URLs, and snippets."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query"
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (1–5). Default: 3"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "get_stock_price",
        "description": (
            "Get the current stock price and market data for a given ticker symbol. "
            "Returns price, daily change, volume, and market cap."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {
                    "type": "string",
                    "description": "Stock ticker symbol, e.g. 'AAPL', 'GOOGL', 'TSLA', 'MSFT', 'NVDA'"
                }
            },
            "required": ["symbol"]
        }
    },
    {
        "name": "convert_currency",
        "description": (
            "Convert an amount from one currency to another using current exchange rates. "
            "Supported currencies: USD, EUR, GBP, JPY, INR, CAD, AUD, CHF, CNY, SGD."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "amount": {
                    "type": "number",
                    "description": "The amount to convert"
                },
                "from_currency": {
                    "type": "string",
                    "description": "Source currency code, e.g. 'USD', 'EUR', 'GBP'"
                },
                "to_currency": {
                    "type": "string",
                    "description": "Target currency code, e.g. 'JPY', 'INR', 'CAD'"
                }
            },
            "required": ["amount", "from_currency", "to_currency"]
        }
    },
    {
        "name": "get_current_datetime",
        "description": (
            "Get the current date and time, optionally in a specific timezone. "
            "Returns formatted date, time, day of week, and UTC offset."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": (
                        "IANA timezone name, e.g. 'UTC', 'US/Eastern', 'Asia/Tokyo', "
                        "'Europe/London', 'Asia/Kolkata'. Default: UTC"
                    )
                }
            },
            "required": []
        }
    }
]


# ─────────────────────────────────────────────
# Simulated data sets
# ─────────────────────────────────────────────

_WEATHER_DB = {
    "London":    {"base_c": 12,  "conditions": ["Cloudy", "Rainy", "Partly Cloudy", "Overcast"], "humidity": 78},
    "Tokyo":     {"base_c": 18,  "conditions": ["Clear", "Partly Cloudy", "Humid"],              "humidity": 65},
    "New York":  {"base_c": 15,  "conditions": ["Clear", "Cloudy", "Windy", "Partly Cloudy"],    "humidity": 60},
    "Sydney":    {"base_c": 22,  "conditions": ["Sunny", "Clear", "Partly Cloudy"],              "humidity": 55},
    "Mumbai":    {"base_c": 32,  "conditions": ["Hot", "Humid", "Partly Cloudy"],                "humidity": 80},
    "Paris":     {"base_c": 14,  "conditions": ["Cloudy", "Clear", "Rainy"],                     "humidity": 72},
    "Dubai":     {"base_c": 38,  "conditions": ["Sunny", "Clear", "Hot"],                        "humidity": 45},
    "Singapore": {"base_c": 30,  "conditions": ["Thunderstorm", "Humid", "Partly Cloudy"],       "humidity": 85},
    "Berlin":    {"base_c": 11,  "conditions": ["Cloudy", "Rainy", "Partly Cloudy"],             "humidity": 74},
    "Toronto":   {"base_c": 10,  "conditions": ["Clear", "Cloudy", "Snowy"],                     "humidity": 62},
    "Cairo":     {"base_c": 35,  "conditions": ["Sunny", "Hot", "Clear"],                        "humidity": 30},
    "Moscow":    {"base_c": -2,  "conditions": ["Snowy", "Cloudy", "Foggy"],                     "humidity": 80},
}

_STOCK_DB = {
    "AAPL": {"name": "Apple Inc.",          "base": 189.50, "sector": "Technology"},
    "GOOGL": {"name": "Alphabet Inc.",      "base": 178.25, "sector": "Technology"},
    "MSFT": {"name": "Microsoft Corp.",     "base": 415.30, "sector": "Technology"},
    "TSLA": {"name": "Tesla Inc.",          "base": 248.75, "sector": "Automotive"},
    "AMZN": {"name": "Amazon.com Inc.",     "base": 195.60, "sector": "E-Commerce"},
    "NVDA": {"name": "NVIDIA Corp.",        "base": 875.00, "sector": "Semiconductors"},
    "META": {"name": "Meta Platforms",      "base": 530.25, "sector": "Social Media"},
    "JPM":  {"name": "JPMorgan Chase",      "base": 210.40, "sector": "Finance"},
    "NFLX": {"name": "Netflix Inc.",        "base": 620.00, "sector": "Streaming"},
    "AMD":  {"name": "Advanced Micro Dev.", "base": 168.50, "sector": "Semiconductors"},
}

# Rates relative to USD
_FX_RATES = {
    "USD": 1.0,    "EUR": 0.92,  "GBP": 0.79,
    "JPY": 149.50, "INR": 83.12, "CAD": 1.36,
    "AUD": 1.53,   "CHF": 0.89,  "CNY": 7.24,
    "SGD": 1.34,
}

_SEARCH_TEMPLATES = [
    {
        "title": "Introduction to {q}",
        "url": "https://en.wikipedia.org/wiki/{slug}",
        "snippet": (
            "{q} is a widely discussed topic with many practical applications. "
            "This article provides a comprehensive overview including history, key concepts, and impact."
        )
    },
    {
        "title": "What is {q}? — Complete Guide 2024",
        "url": "https://www.techguide.com/what-is-{slug}",
        "snippet": (
            "Everything you need to know about {q}. Covering basics, advanced concepts, "
            "and real-world applications. Updated for 2024 with the latest developments."
        )
    },
    {
        "title": "{q} — Latest Research & Trends",
        "url": "https://research.example.com/{slug}-research",
        "snippet": (
            "Recent studies on {q} show significant advancements. Experts discuss "
            "implications, emerging trends, and future directions in this field."
        )
    },
    {
        "title": "How {q} Works — Step by Step",
        "url": "https://howstuffworks.com/{slug}",
        "snippet": (
            "A detailed breakdown of how {q} works, with step-by-step explanations "
            "and illustrative examples for all experience levels."
        )
    },
    {
        "title": "{q}: Pros, Cons, and Best Practices",
        "url": "https://bestpractices.io/{slug}",
        "snippet": (
            "Explore the advantages and disadvantages of {q}, along with best practices "
            "from industry experts and real-world case studies."
        )
    },
]


# ─────────────────────────────────────────────
# Implementation functions
# ─────────────────────────────────────────────

def get_weather(city: str, unit: str = "celsius") -> dict:
    city_title = city.strip().title()
    matched = next(
        (k for k in _WEATHER_DB if city_title.lower() in k.lower() or k.lower() in city_title.lower()),
        None
    )

    if matched:
        data = _WEATHER_DB[matched]
        display_city = matched
    else:
        data = {"base_c": 20, "conditions": ["Clear", "Partly Cloudy"], "humidity": 60}
        display_city = city_title

    temp_c = data["base_c"] + random.uniform(-3, 3)
    condition = random.choice(data["conditions"])
    humidity = max(0, min(100, data["humidity"] + random.randint(-5, 5)))
    wind_kmh = round(random.uniform(5, 35), 1)
    feels_c = temp_c - random.uniform(1, 5)

    if unit == "fahrenheit":
        fmt = lambda c: f"{round(c * 9 / 5 + 32, 1)}°F"
    else:
        fmt = lambda c: f"{round(c, 1)}°C"

    return {
        "city": display_city,
        "temperature": fmt(temp_c),
        "feels_like": fmt(feels_c),
        "conditions": condition,
        "humidity": f"{humidity}%",
        "wind_speed": f"{wind_kmh} km/h",
    }


def calculate(expression: str) -> dict:
    safe_names = {
        k: getattr(math, k)
        for k in dir(math)
        if not k.startswith("_")
    }
    safe_names.update({"abs": abs, "round": round, "min": min, "max": max, "pow": pow})

    try:
        code = compile(expression.strip(), "<expr>", "eval")
        for name in code.co_names:
            if name not in safe_names:
                return {"error": f"Unsupported name: '{name}'. Only math functions are allowed."}

        result = eval(code, {"__builtins__": {}}, safe_names)

        if isinstance(result, float):
            if math.isinf(result):
                return {"error": "Result is infinity — check for division by zero or overflow."}
            if math.isnan(result):
                return {"error": "Result is NaN — check your expression."}
            result = round(result, 10)

        return {"expression": expression, "result": result}

    except ZeroDivisionError:
        return {"error": "Division by zero."}
    except (ValueError, TypeError) as exc:
        return {"error": str(exc)}
    except SyntaxError:
        return {"error": f"Invalid syntax in expression: '{expression}'"}
    except Exception:
        return {"error": f"Could not evaluate: '{expression}'"}


def web_search(query: str, num_results: int = 3) -> dict:
    num_results = max(1, min(5, int(num_results)))
    slug = query.lower().replace(" ", "-")[:60]

    results = []
    for tmpl in _SEARCH_TEMPLATES[:num_results]:
        results.append({
            "title":   tmpl["title"].format(q=query, slug=slug),
            "url":     tmpl["url"].format(q=query, slug=slug),
            "snippet": tmpl["snippet"].format(q=query, slug=slug),
        })

    return {
        "query": query,
        "approximate_total": f"{random.randint(1, 99)},{random.randint(100, 999):03d},000 results",
        "results": results,
    }


def get_stock_price(symbol: str) -> dict:
    sym = symbol.upper().strip()
    if sym not in _STOCK_DB:
        supported = ", ".join(_STOCK_DB.keys())
        return {"error": f"Symbol '{sym}' not found. Supported: {supported}"}

    data = _STOCK_DB[sym]
    pct = random.uniform(-3.5, 3.5)
    price = round(data["base"] * (1 + pct / 100), 2)
    change = round(price - data["base"], 2)
    volume = random.randint(15_000_000, 90_000_000)
    mkt_cap_b = round(price * random.randint(6, 35), 1)

    sign = "+" if change >= 0 else ""
    return {
        "symbol": sym,
        "company": data["name"],
        "sector": data["sector"],
        "price": f"${price:.2f}",
        "change": f"{sign}{change:.2f}",
        "change_pct": f"{sign}{pct:.2f}%",
        "day_high": f"${round(price * 1.015, 2):.2f}",
        "day_low":  f"${round(price * 0.985, 2):.2f}",
        "volume": f"{volume:,}",
        "market_cap": f"${mkt_cap_b:.1f}B",
    }


def convert_currency(amount: float, from_currency: str, to_currency: str) -> dict:
    f = from_currency.upper().strip()
    t = to_currency.upper().strip()
    supported = ", ".join(_FX_RATES.keys())

    if f not in _FX_RATES:
        return {"error": f"Unsupported source currency '{f}'. Supported: {supported}"}
    if t not in _FX_RATES:
        return {"error": f"Unsupported target currency '{t}'. Supported: {supported}"}

    usd_amount = amount / _FX_RATES[f]
    converted = usd_amount * _FX_RATES[t]
    rate = _FX_RATES[t] / _FX_RATES[f]

    return {
        "original": f"{amount:,.2f} {f}",
        "converted": f"{converted:,.4f} {t}",
        "exchange_rate": f"1 {f} = {rate:.4f} {t}",
        "inverse_rate": f"1 {t} = {1 / rate:.4f} {f}",
    }


def get_current_datetime(timezone: str = "UTC") -> dict:
    tz_name = timezone.strip() or "UTC"

    if HAS_ZONEINFO:
        try:
            tz = ZoneInfo(tz_name)
            now = datetime.now(tz)
        except (ZoneInfoNotFoundError, KeyError):
            now = datetime.now(dt_timezone.utc)
            tz_name = "UTC"
    else:
        now = datetime.now(dt_timezone.utc)
        tz_name = "UTC"

    return {
        "timezone": tz_name,
        "datetime": now.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "date": now.strftime("%A, %B %d, %Y"),
        "time": now.strftime("%I:%M:%S %p"),
        "utc_offset": now.strftime("%z") or "+0000",
        "unix_timestamp": int(now.timestamp()),
    }


# ─────────────────────────────────────────────
# Dispatcher — called by the agent loop
# ─────────────────────────────────────────────

_TOOL_MAP = {
    "get_weather":        get_weather,
    "calculate":          calculate,
    "web_search":         web_search,
    "get_stock_price":    get_stock_price,
    "convert_currency":   convert_currency,
    "get_current_datetime": get_current_datetime,
}


def execute_tool(name: str, inputs: dict) -> str:
    """Execute a tool by name and return a JSON string result."""
    fn = _TOOL_MAP.get(name)
    if fn is None:
        result = {"error": f"Unknown tool: '{name}'"}
    else:
        try:
            result = fn(**inputs)
        except TypeError as exc:
            result = {"error": f"Bad arguments for '{name}': {exc}"}
        except Exception as exc:
            result = {"error": f"Tool '{name}' failed: {exc}"}

    return json.dumps(result, indent=2)
