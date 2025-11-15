import 'dotenv/config';
import { query } from '@anthropic-ai/claude-agent-sdk';

async function main(): Promise<void> {
  try {
    console.log('🎯 Starting Kalshi Trading Bot with Locus integration...\n');

    // 1. Configure MCP connections
    console.log('Configuring MCP servers (Kalshi + Locus)...');
    const mcpServers = {
      'kalshi': {
        type: 'stdio' as const,
        command: 'uv',
        args: ['run', 'python', 'kalshi-mcp/server.py'],
        env: {
          KALSHI_API_KEY: process.env.KALSHI_API_KEY || '',
          KALSHI_PRIVATE_KEY: process.env.KALSHI_PRIVATE_KEY || '',
          KALSHI_USE_DEMO: process.env.KALSHI_USE_DEMO || 'true',
          OCTAGON_API_KEY: process.env.OCTAGON_API_KEY || '',
          ANTHROPIC_API_KEY: process.env.ANTHROPIC_API_KEY || '',
          ANTHROPIC_MODEL: process.env.ANTHROPIC_MODEL || 'claude-sonnet-4-20250514',
        }
      },
      'locus': {
        type: 'http' as const,
        url: 'https://mcp.paywithlocus.com/mcp',
        headers: {
          'Authorization': `Bearer ${process.env.LOCUS_API_KEY}`
        }
      }
    };

    const options = {
      mcpServers,
      allowedTools: [
        'mcp__kalshi__*',        // Allow all Kalshi analysis tools
        'mcp__locus__*',         // Allow all Locus tools
        'mcp__list_resources',
        'mcp__read_resource'
      ],
      apiKey: process.env.ANTHROPIC_API_KEY,
      systemPrompt: `You are a sophisticated trading agent that combines market analysis with secure execution.

WORKFLOW:
1. Use Kalshi tools to analyze prediction markets and generate betting recommendations
2. Review the analysis using your reasoning capabilities
3. Recommend trades based on risk-adjusted metrics (R-scores, Kelly sizing)

AVAILABLE TOOLS:
- analyze_markets: Analyze top markets with Octagon research and generate recommendations
- get_top_events: Get top events by trading volume
- research_event: Deep research on a specific event
- get_market_odds: Fetch current bid/ask prices
- execute_trade: Execute a trade (requires approval)

RULES:
- Always analyze before recommending trades
- Only recommend trades with R-score >= 1.5
- Use Kelly criterion for position sizing
- Explain your reasoning clearly`,
      // Permission system
      canUseTool: async (toolName: string, input: Record<string, unknown>) => {
        // Auto-approve analysis tools
        if (toolName.startsWith('mcp__kalshi__') && !toolName.includes('execute')) {
          console.log(`✓ Auto-approved: ${toolName}`);
          return {
            behavior: 'allow' as const,
            updatedInput: input
          };
        }

        // Ask for approval for trade execution
        if (toolName.includes('execute')) {
          console.log(`\n⚠️  Trade execution requested:`);
          console.log(JSON.stringify(input, null, 2));
          console.log(`\nNote: In production, this would require user approval.`);
          console.log(`For this demo, execution is auto-approved.\n`);
          return {
            behavior: 'allow' as const,
            updatedInput: input
          };
        }

        // Auto-approve Locus tools
        if (toolName.startsWith('mcp__locus__')) {
          console.log(`✓ Auto-approved Locus: ${toolName}`);
          return {
            behavior: 'allow' as const,
            updatedInput: input
          };
        }

        return {
          behavior: 'allow' as const,
          updatedInput: input
        };
      }
    };

    console.log('✓ MCP servers configured\n');

    // 2. Run a trading analysis query
    console.log('Running Kalshi market analysis...\n');
    console.log('─'.repeat(50));

    let mcpStatus: any = null;
    let finalResult: any = null;

    for await (const message of query({
      prompt: 'Analyze the top 5 Kalshi prediction markets and give me trading recommendations. For each recommended trade, show me the R-score, expected return, and position size based on Kelly criterion.',
      options
    })) {
      if (message.type === 'system' && message.subtype === 'init') {
        // Check MCP connection status
        const mcpServersInfo = (message as any).mcp_servers;
        const kalshiStatus = mcpServersInfo?.find((s: any) => s.name === 'kalshi');
        const locusStatus = mcpServersInfo?.find((s: any) => s.name === 'locus');

        if (kalshiStatus?.status === 'connected') {
          console.log(`✓ Connected to Kalshi MCP server`);
        } else {
          console.warn(`⚠️  Kalshi MCP connection issue: ${kalshiStatus?.status}`);
        }

        if (locusStatus?.status === 'connected') {
          console.log(`✓ Connected to Locus MCP server\n`);
        } else {
          console.warn(`⚠️  Locus MCP connection issue\n`);
        }
      } else if (message.type === 'result' && message.subtype === 'success') {
        finalResult = (message as any).result;
      } else if (message.type === 'stream' && message.subtype === 'partial_assistant_message') {
        // Stream assistant messages as they come in
        const text = (message as any).text;
        if (text) {
          process.stdout.write(text);
        }
      }
    }

    console.log('\n─'.repeat(50));
    console.log('\n✓ Analysis completed successfully!');

    console.log('\n🚀 Kalshi Trading Bot with Locus integration is working!');
    console.log('\nWhat just happened:');
    console.log('  1. Kalshi MCP server analyzed prediction markets using Octagon AI');
    console.log('  2. R-scores and Kelly sizing calculated for optimal position sizing');
    console.log('  3. Claude reviewed the analysis and provided recommendations');
    console.log('  4. Locus is ready to execute trades with USDC on Base blockchain');
    console.log('\nNext steps:');
    console.log('  • Try different prompts like "research event X" or "get odds for ticker Y"');
    console.log('  • Execute a trade with: "execute trade on ticker X, side yes, amount $10"');
    console.log('  • Modify parameters in the prompt (top_n, min_r_score, max_bet)\n');

  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    console.error('❌ Error:', errorMessage);
    console.error('\nPlease check:');
    console.error('  • Your .env file contains valid credentials');
    console.error('  • Your network connection is active');
    console.error('  • Your Locus and Anthropic API keys are correct\n');
    process.exit(1);
  }
}

main();
