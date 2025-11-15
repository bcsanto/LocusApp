# Kalshi Trading Bot with Locus Integration

A sophisticated prediction market trading system that combines Kalshi's trading API with Octagon AI research, Claude's reasoning, and Locus payment infrastructure.

## Architecture

This unified application merges two powerful systems:

- **Kalshi-tradebot**: Advanced analytics engine with Octagon AI research, R-score calculations, and Kelly criterion position sizing
- **LocusApp**: Claude Agent SDK orchestrator with Locus payment integration

### Workflow

```
┌─────────────────────────────────────────────────────────┐
│                LocusApp (TypeScript)                    │
│           Claude Agent SDK Orchestrator                 │
│                                                          │
│  User Query → Claude → Tool Selection → Execution       │
└───────────┬─────────────────────────┬───────────────────┘
            │                         │
            ▼                         ▼
┌───────────────────────┐   ┌─────────────────────────┐
│   Kalshi MCP Server   │   │   Locus MCP Server      │
│      (Python)         │   │    (External)           │
│                       │   │                         │
│ • analyze_markets     │   │ • Payment execution     │
│ • research_event      │   │ • Balance checking      │
│ • get_market_odds     │   │ • Transaction history   │
│ • execute_trade       │   │                         │
└───────────┬───────────┘   └─────────┬───────────────┘
            │                         │
            ▼                         ▼
    ┌─────────────┐          ┌──────────────┐
    │   Kalshi    │          │ USDC/Base    │
    │     API     │          │  Blockchain  │
    └─────────────┘          └──────────────┘
```

### Three-Phase Process:

1. **Analysis** (Kalshi MCP)
   - Fetches top markets by volume
   - Deep research with Octagon AI
   - Calculates R-scores and Kelly sizing
   - Generates structured betting decisions

2. **Decision** (Claude Agent)
   - Reviews analysis with reasoning capabilities
   - Evaluates risk-adjusted metrics
   - Recommends optimal trades

3. **Execution** (Kalshi API)
   - Places trades directly via Kalshi API
   - Future: Locus USDC payment integration

## Features

### Analytics Engine
- **Octagon AI Research**: Deep market analysis with sentiment and news
- **Claude Sonnet 4.5**: Advanced reasoning for probability extraction and analysis
- **R-Score Filtering**: Risk-adjusted edge calculations (z-scores)
- **Kelly Criterion**: Optimal position sizing based on bankroll
- **Portfolio Management**: Top N positions by R-score

### Trading Tools
- `analyze_markets`: Full analysis with recommendations
- `get_top_events`: Top events by 24h volume
- `research_event`: Deep research on specific event
- `get_market_odds`: Current bid/ask prices
- `execute_trade`: Place orders (with approval)

### Risk Management
- Minimum R-score threshold (default: 1.5)
- Kelly fraction sizing (half-Kelly: 0.5)
- Maximum bet limits
- Position size constraints

## Setup

### Prerequisites

1. **Node.js** (>=18.0.0) - For TypeScript runtime
2. **Python** (>=3.9) - For Kalshi MCP server
3. **uv** - Fast Python package manager

Install uv:
```bash
# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Installation

1. **Clone and install dependencies:**

```bash
# Install Node.js dependencies
npm install

# Install Python dependencies for Kalshi MCP
cd kalshi-mcp
uv sync
cd ..
```

2. **Configure environment variables:**

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your API keys
```

Required API keys:
- `LOCUS_API_KEY` - From https://locus.ai
- `ANTHROPIC_API_KEY` - From https://console.anthropic.com (used for Claude Sonnet 4.5)
- `KALSHI_API_KEY` - From https://kalshi.com
- `KALSHI_PRIVATE_KEY` - RSA private key from Kalshi
- `OCTAGON_API_KEY` - From https://octagon.ai

**Note:** OpenAI API key is NOT required - we use Claude Sonnet 4.5 for all reasoning and structured outputs!

### Getting API Keys

#### Kalshi API Key & Private Key
1. Sign up at https://kalshi.com
2. Go to Settings → API
3. Generate API key and download private key
4. For `.env`, format the private key with `\n` for line breaks:
   ```
   KALSHI_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----\nMIIE...\n...\n-----END RSA PRIVATE KEY-----
   ```

#### Demo vs Production
- Set `KALSHI_USE_DEMO=true` to use demo environment (play money)
- Set `KALSHI_USE_DEMO=false` to use production (real money)

## Usage

### Run the Trading Bot

```bash
npm start
```

This will:
1. Connect to Kalshi and Locus MCP servers
2. Analyze top 5 prediction markets
3. Generate trading recommendations
4. Display R-scores, expected returns, and position sizes

### Example Prompts

Modify the prompt in `index.ts` to:

**Analyze markets:**
```typescript
prompt: 'Analyze the top 10 Kalshi markets with min R-score of 2.0'
```

**Research specific event:**
```typescript
prompt: 'Research the event KXTHEOPEN-25 in detail'
```

**Get market odds:**
```typescript
prompt: 'Get current odds for markets: KXTHEOPEN-25-DMCC, KXTHEOPEN-25-DJOHNSON'
```

**Execute trade:**
```typescript
prompt: 'Execute a $10 YES trade on KXTHEOPEN-25-DMCC'
```

## Configuration

### Trading Parameters

Edit `.env` to adjust:

```bash
# Risk Management
Z_THRESHOLD=1.5              # Minimum R-score (1.5 = 1.5 std deviations)
MAX_BET_AMOUNT=100.0         # Maximum bet per market

# Kelly Sizing
BANKROLL=1000.0              # Total bankroll
KELLY_FRACTION=0.5           # Fractional Kelly (0.5 = half-Kelly)
MAX_KELLY_BET_FRACTION=0.1   # Max 10% of bankroll per bet
```

### Understanding R-Scores

R-score = (research_probability - market_price) / sqrt(variance)

- **R-score >= 2.0**: Strong edge (2 standard deviations)
- **R-score >= 1.5**: Good edge (default threshold)
- **R-score >= 1.0**: Moderate edge
- **R-score < 1.0**: Weak edge (skip)

## Project Structure

```
LocusApp/
├── index.ts                      # Main entry point (TypeScript)
├── package.json                  # Node.js dependencies
├── .env                          # API keys (gitignored)
├── .env.example                  # Environment template
├── kalshi-mcp/                   # Kalshi MCP Server (Python)
│   ├── server.py                 # MCP server implementation
│   ├── pyproject.toml            # Python dependencies
│   └── core/                     # Analytics modules
│       ├── kalshi_client.py      # Kalshi API client
│       ├── research_client.py    # Octagon AI client
│       ├── analytics.py          # R-scores, Kelly sizing
│       ├── models.py             # Pydantic models
│       ├── config.py             # Configuration
│       └── openai_utils.py       # OpenAI utilities
└── README.md                     # This file
```

## How It Works

### 1. Analysis Phase (Python)

The Kalshi MCP server:
1. Fetches top events by 24h volume
2. Researches each event with Octagon AI (deep research)
3. Extracts probabilities using Claude Sonnet 4.5 with advanced reasoning
4. Fetches current market bid/ask prices
5. Calculates R-scores and Kelly fractions
6. Generates betting decisions with position sizes

### 2. Decision Phase (TypeScript)

Claude Agent:
1. Receives structured analysis from Kalshi MCP
2. Reviews risk-adjusted metrics (R-scores)
3. Evaluates expected returns and Kelly sizing
4. Recommends optimal trades
5. Explains reasoning

### 3. Execution Phase (Python)

Direct Kalshi API execution:
- Places market orders with `buy_max_cost` limits
- Tracks order IDs and confirmations
- Future: Locus USDC payment integration

## Troubleshooting

### MCP Connection Issues

If Kalshi MCP fails to connect:

```bash
# Test Python MCP server directly
cd kalshi-mcp
uv run python server.py
```

Check logs for:
- Missing API keys
- Invalid private key format
- Network connectivity issues

### Private Key Format

Ensure `.env` has proper line breaks:

```bash
# WRONG (no line breaks)
KALSHI_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----MIIEpAI...-----END RSA PRIVATE KEY-----

# CORRECT (with \n)
KALSHI_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----\nMIIEpAI...\n...\n-----END RSA PRIVATE KEY-----
```

### Demo Mode

Always test with demo mode first:

```bash
KALSHI_USE_DEMO=true
```

## Security

- All API keys in `.env` (gitignored)
- Locus permission system for execution approval
- Demo mode for testing without real money
- R-score filtering prevents bad trades

## Future Enhancements

- [ ] Full Locus USDC payment integration
- [ ] Multi-event portfolio optimization
- [ ] Real-time market streaming
- [ ] Automated hedge management
- [ ] Backtesting framework
- [ ] Web dashboard for monitoring

## License

MIT

## Credits

Built by combining:
- [Kalshi-tradebot](https://github.com/bcsanto/Kalshi-tradebot) - Analytics engine
- [LocusApp](https://locus.ai) - Agentic orchestration
- [Octagon AI](https://octagon.ai) - Deep research
- [Claude](https://anthropic.com) - Reasoning and decisions
- [Locus](https://locus.ai) - Payment infrastructure

---

**Happy Trading! 🚀**
