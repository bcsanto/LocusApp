"""
Kalshi MCP Server for LocusApp integration.
Provides tools for market analysis and trade execution.
"""
import os
import sys
import asyncio
import json
from typing import Any, Dict, List
from loguru import logger

from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server

# Add core modules to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'core'))

from core.config import load_config
from core.kalshi_client import KalshiClient
from core.research_client import OctagonClient
from core.analytics import calculate_risk_adjusted_metrics, calculate_kelly_position_size
from core.models import BettingDecision, MarketAnalysis
from anthropic import AsyncAnthropic


# Global clients (initialized on startup)
kalshi_client: KalshiClient = None
octagon_client: OctagonClient = None
anthropic_client: AsyncAnthropic = None
config = None


app = Server("kalshi-trading")


@app.list_tools()
async def list_tools() -> List[Tool]:
    """List available Kalshi trading tools."""
    return [
        Tool(
            name="analyze_markets",
            description="Analyze top Kalshi markets and generate trading recommendations with R-scores, Kelly sizing, and risk metrics",
            inputSchema={
                "type": "object",
                "properties": {
                    "top_n": {
                        "type": "number",
                        "description": "Number of top events to analyze by volume (default: 10)",
                        "default": 10
                    },
                    "min_r_score": {
                        "type": "number",
                        "description": "Minimum R-score threshold for recommendations (default: 1.5)",
                        "default": 1.5
                    },
                    "max_bet": {
                        "type": "number",
                        "description": "Maximum bet amount per market (default: 100)",
                        "default": 100
                    }
                }
            }
        ),
        Tool(
            name="research_event",
            description="Research a specific event using Octagon AI deep research",
            inputSchema={
                "type": "object",
                "properties": {
                    "event_ticker": {
                        "type": "string",
                        "description": "Event ticker symbol (e.g., 'KXTHEOPEN-25')"
                    }
                },
                "required": ["event_ticker"]
            }
        ),
        Tool(
            name="get_market_odds",
            description="Get current bid/ask prices for specific markets",
            inputSchema={
                "type": "object",
                "properties": {
                    "tickers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of market ticker symbols"
                    }
                },
                "required": ["tickers"]
            }
        ),
        Tool(
            name="execute_trade",
            description="Execute a trade on Kalshi (requires approval)",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "Market ticker symbol"
                    },
                    "side": {
                        "type": "string",
                        "enum": ["yes", "no"],
                        "description": "Side to trade (yes or no)"
                    },
                    "amount": {
                        "type": "number",
                        "description": "Amount to bet in dollars"
                    }
                },
                "required": ["ticker", "side", "amount"]
            }
        ),
        Tool(
            name="get_top_events",
            description="Get top events by 24h trading volume",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "number",
                        "description": "Number of events to return (default: 20)",
                        "default": 20
                    }
                }
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> List[TextContent]:
    """Handle tool calls."""
    try:
        if name == "analyze_markets":
            return await analyze_markets(arguments)
        elif name == "research_event":
            return await research_event(arguments)
        elif name == "get_market_odds":
            return await get_market_odds(arguments)
        elif name == "execute_trade":
            return await execute_trade(arguments)
        elif name == "get_top_events":
            return await get_top_events(arguments)
        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    except Exception as e:
        logger.error(f"Error in {name}: {e}")
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def analyze_markets(args: Dict) -> List[TextContent]:
    """Analyze top markets and generate recommendations."""
    top_n = args.get("top_n", 10)
    min_r_score = args.get("min_r_score", 1.5)
    max_bet = args.get("max_bet", 100.0)

    logger.info(f"Analyzing top {top_n} markets with min R-score {min_r_score}")

    # Step 1: Get top events
    events = await kalshi_client.get_events(limit=top_n)
    logger.info(f"Found {len(events)} events")

    if not events:
        return [TextContent(type="text", text="No events found")]

    # Step 2: Research each event with Octagon (simplified - first 3 events for demo)
    analysis_results = []
    for event in events[:3]:  # Limit to 3 for demo
        event_ticker = event.get("event_ticker")
        markets = event.get("markets", [])

        if not markets:
            continue

        # Research with Octagon
        logger.info(f"Researching event {event_ticker}")
        research = await octagon_client.research_event(event, markets)

        # Extract probabilities using OpenAI
        probabilities = await extract_probabilities(research, markets)

        # Get current market odds
        market_odds = {}
        for market in markets[:5]:  # Top 5 markets
            ticker = market.get("ticker")
            odds = await kalshi_client.get_market_with_odds(ticker)
            if odds:
                market_odds[ticker] = odds

        # Generate decisions
        decisions = []
        for prob in probabilities.get("markets", []):
            ticker = prob["ticker"]
            if ticker not in market_odds:
                continue

            odds = market_odds[ticker]
            yes_bid = odds.get("yes_bid", 0) / 100  # Convert to 0-1
            yes_ask = odds.get("yes_ask", 0) / 100
            market_price = (yes_bid + yes_ask) / 2 if yes_bid and yes_ask else 0

            if market_price <= 0:
                continue

            research_prob = prob["research_probability"] / 100  # Convert to 0-1

            # Calculate metrics for YES side
            metrics = calculate_risk_adjusted_metrics(research_prob, market_price, "buy_yes")

            if metrics["r_score"] >= min_r_score:
                # Calculate Kelly position size
                bet_amount = calculate_kelly_position_size(
                    metrics["kelly_fraction"],
                    config.bankroll,
                    config.kelly_fraction,
                    config.max_kelly_bet_fraction,
                    max_bet
                )

                decisions.append({
                    "ticker": ticker,
                    "action": "buy_yes",
                    "confidence": prob["confidence"],
                    "amount": round(bet_amount, 2),
                    "reasoning": prob["reasoning"],
                    "r_score": round(metrics["r_score"], 2),
                    "expected_return": round(metrics["expected_return"] * 100, 1),  # As percentage
                    "research_probability": round(research_prob * 100, 1),
                    "market_price": round(market_price * 100, 1)
                })

        if decisions:
            analysis_results.append({
                "event": event_ticker,
                "title": event.get("title"),
                "decisions": decisions
            })

    # Format results as JSON
    result = {
        "analyzed_events": len(events[:3]),
        "total_decisions": sum(len(r["decisions"]) for r in analysis_results),
        "results": analysis_results
    }

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def research_event(args: Dict) -> List[TextContent]:
    """Research a specific event with Octagon."""
    event_ticker = args.get("event_ticker")

    logger.info(f"Researching event {event_ticker}")

    # Get event details
    events = await kalshi_client.get_events(limit=100)
    event = next((e for e in events if e.get("event_ticker") == event_ticker), None)

    if not event:
        return [TextContent(type="text", text=f"Event {event_ticker} not found")]

    markets = event.get("markets", [])
    research = await octagon_client.research_event(event, markets)

    return [TextContent(type="text", text=research)]


async def get_market_odds(args: Dict) -> List[TextContent]:
    """Get current market odds."""
    tickers = args.get("tickers", [])

    results = []
    for ticker in tickers:
        odds = await kalshi_client.get_market_with_odds(ticker)
        if odds:
            results.append(odds)

    return [TextContent(type="text", text=json.dumps(results, indent=2))]


async def execute_trade(args: Dict) -> List[TextContent]:
    """Execute a trade on Kalshi."""
    ticker = args.get("ticker")
    side = args.get("side")
    amount = args.get("amount")

    logger.info(f"Executing trade: {ticker} {side} ${amount}")

    result = await kalshi_client.place_order(ticker, side, amount)

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def get_top_events(args: Dict) -> List[TextContent]:
    """Get top events by volume."""
    limit = args.get("limit", 20)

    events = await kalshi_client.get_events(limit=limit)

    # Simplify event data
    simple_events = []
    for event in events:
        simple_events.append({
            "event_ticker": event.get("event_ticker"),
            "title": event.get("title"),
            "volume_24h": event.get("volume_24h"),
            "num_markets": len(event.get("markets", []))
        })

    return [TextContent(type="text", text=json.dumps(simple_events, indent=2))]


async def extract_probabilities(research: str, markets: List[Dict]) -> Dict:
    """Extract probabilities from research using Claude Sonnet 4.5."""
    from core.anthropic_utils import claude_parse_pydantic
    from core.models import ProbabilityExtraction

    try:
        # Create prompt
        market_list = "\n".join([f"- {m.get('ticker')}: {m.get('title')}" for m in markets[:10]])

        messages = [{
            "role": "user",
            "content": f"""Based on this research, extract probability predictions for each market.

Research:
{research[:3000]}

Markets:
{market_list}

For each market, provide:
- ticker (exact match from list above)
- title (from list above)
- research_probability (0-100, your predicted probability of YES outcome)
- reasoning (brief explanation of your prediction)
- confidence (0-1, how confident you are in this prediction)

Use your reasoning capabilities to analyze the research and make informed probability assessments."""
        }]

        result = await claude_parse_pydantic(
            anthropic_client,
            model="claude-sonnet-4-20250514",
            messages=messages,
            response_format=ProbabilityExtraction,
            system_prompt="You are an expert prediction market analyst. Extract structured probability data from research.",
            max_tokens=4096
        )

        return {"markets": [m.model_dump() for m in result.markets]}

    except Exception as e:
        logger.error(f"Error extracting probabilities: {e}")
        # Return empty results
        return {"markets": []}


async def main():
    """Start the MCP server."""
    global kalshi_client, octagon_client, anthropic_client, config

    # Load configuration from environment
    kalshi_key = os.getenv("KALSHI_API_KEY")
    kalshi_private_key = os.getenv("KALSHI_PRIVATE_KEY")
    octagon_key = os.getenv("OCTAGON_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    use_demo = os.getenv("KALSHI_USE_DEMO", "true").lower() == "true"

    if not all([kalshi_key, kalshi_private_key, octagon_key, anthropic_key]):
        logger.error("Missing required environment variables")
        sys.exit(1)

    # Initialize configuration
    kalshi_config, octagon_config, anthropic_config, mcp_config = load_config(
        kalshi_key, kalshi_private_key, octagon_key, anthropic_key, use_demo
    )
    config = mcp_config

    # Initialize clients
    kalshi_client = KalshiClient(kalshi_config)
    await kalshi_client.login()

    octagon_client = OctagonClient(octagon_config)

    anthropic_client = AsyncAnthropic(
        api_key=anthropic_config.api_key
    )

    logger.info("Kalshi MCP Server initialized with Claude Sonnet 4.5")

    # Run stdio server
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
