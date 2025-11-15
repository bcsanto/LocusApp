"""
Configuration management for Kalshi MCP server.
"""
import os
from typing import Optional
from pathlib import Path
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class KalshiConfig(BaseModel):
    """Kalshi API configuration."""
    api_key: str = Field(..., description="Kalshi API key")
    private_key: str = Field(..., description="Kalshi private key (PEM format)")
    use_demo: bool = Field(default=True, description="Use demo environment")

    @property
    def base_url(self) -> str:
        """Get the appropriate base URL based on environment."""
        if self.use_demo:
            return "https://demo-api.kalshi.co"
        return "https://api.elections.kalshi.com"

    @field_validator('private_key')
    @classmethod
    def validate_private_key(cls, v):
        """Validate and format private key."""
        if not v or v == "your_kalshi_private_key_here":
            raise ValueError("KALSHI_PRIVATE_KEY is required.")

        # If it looks like a file path, try to read it
        if not v.startswith('-----BEGIN') and (Path(v).exists() or v.endswith('.pem')):
            try:
                with open(v, 'r') as f:
                    v = f.read()
            except Exception as e:
                raise ValueError(f"Could not read private key file '{v}': {e}")

        # Basic validation that it looks like a PEM key
        if not v.strip().startswith('-----BEGIN') or not v.strip().endswith('-----'):
            raise ValueError(
                "Private key must be in PEM format starting with '-----BEGIN' and ending with '-----'."
            )

        return v


class OctagonConfig(BaseModel):
    """Octagon Deep Research API configuration."""
    api_key: str = Field(..., description="Octagon API key")
    base_url: str = Field(default="https://api-gateway.octagonagents.com/v1", description="Octagon API base URL")

    @field_validator('api_key')
    @classmethod
    def validate_api_key(cls, v):
        if not v or v == "your_octagon_api_key_here":
            raise ValueError("OCTAGON_API_KEY is required.")
        return v


class AnthropicConfig(BaseModel):
    """Anthropic Claude API configuration."""
    api_key: str = Field(..., description="Anthropic API key")
    model: str = Field(default="claude-sonnet-4-20250514", description="Claude model to use")

    @field_validator('api_key')
    @classmethod
    def validate_api_key(cls, v):
        if not v or v == "your_anthropic_api_key_here":
            raise ValueError("ANTHROPIC_API_KEY is required.")
        return v


class MCPConfig(BaseSettings):
    """Main MCP server configuration."""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra='allow')

    # Bot settings
    max_bet_amount: float = Field(default=100.0, description="Maximum bet amount per market")
    max_events_to_analyze: int = Field(default=50, description="Number of top events to analyze")
    z_threshold: float = Field(default=1.5, description="Minimum R-score threshold for bets")
    enable_kelly_sizing: bool = Field(default=True, description="Use Kelly criterion for position sizing")
    kelly_fraction: float = Field(default=0.5, ge=0.1, le=1.0, description="Fraction of Kelly (0.5 = half-Kelly)")
    max_kelly_bet_fraction: float = Field(default=0.1, description="Maximum fraction of bankroll per bet")
    bankroll: float = Field(default=1000.0, description="Total bankroll for Kelly sizing")


def load_config(kalshi_key: str, kalshi_private_key: str, octagon_key: str, anthropic_key: str, use_demo: bool = True) -> tuple[KalshiConfig, OctagonConfig, AnthropicConfig, MCPConfig]:
    """Load and validate configuration from environment or parameters."""

    kalshi_config = KalshiConfig(
        api_key=kalshi_key,
        private_key=kalshi_private_key,
        use_demo=use_demo
    )

    octagon_config = OctagonConfig(
        api_key=octagon_key,
        base_url=os.getenv("OCTAGON_BASE_URL", "https://api-gateway.octagonagents.com/v1")
    )

    anthropic_config = AnthropicConfig(
        api_key=anthropic_key,
        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
    )

    mcp_config = MCPConfig()

    return kalshi_config, octagon_config, anthropic_config, mcp_config
