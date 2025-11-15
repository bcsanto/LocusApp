"""
Analytics utilities for calculating risk-adjusted metrics.
"""
import math
from typing import Dict
from loguru import logger


def calculate_risk_adjusted_metrics(research_prob: float, market_price: float, action: str) -> Dict[str, float]:
    """
    Calculate hedge-fund style risk-adjusted metrics.

    Args:
        research_prob: Research probability (0-1)
        market_price: Market price (0-1)
        action: "buy_yes" or "buy_no"

    Returns:
        dict with expected_return, r_score, kelly_fraction
    """
    try:
        # Adjust probabilities based on action
        if action == "buy_yes":
            p = research_prob  # Our probability of YES
            y = market_price   # Market price of YES
        elif action == "buy_no":
            p = 1 - research_prob  # Our probability of NO (1 - research_prob_of_yes)
            y = market_price       # Market price of NO
        else:
            return {"expected_return": 0.0, "r_score": 0.0, "kelly_fraction": 0.0}

        # Prevent division by zero and invalid probabilities
        if y <= 0 or y >= 1 or p <= 0 or p >= 1:
            return {"expected_return": 0.0, "r_score": 0.0, "kelly_fraction": 0.0}

        # Expected return on capital: E[R] = (p-y)/y
        expected_return = (p - y) / y

        # Risk-Adjusted Edge (R-score): (p-y)/sqrt(p*(1-p))
        # This is the z-score - how many standard deviations away from fair value
        variance = p * (1 - p)
        if variance <= 0:
            return {"expected_return": expected_return, "r_score": 0.0, "kelly_fraction": 0.0}

        r_score = (p - y) / math.sqrt(variance)

        # Kelly fraction: f_kelly = (p-y)/(1-y)
        # This gives the optimal fraction of bankroll to bet
        if y >= 1:
            kelly_fraction = 0.0
        else:
            kelly_fraction = (p - y) / (1 - y)
            # Ensure Kelly fraction is reasonable (between 0 and 1)
            kelly_fraction = max(0.0, min(1.0, kelly_fraction))

        return {
            "expected_return": expected_return,
            "r_score": r_score,
            "kelly_fraction": kelly_fraction
        }

    except Exception as e:
        logger.warning(f"Error calculating risk metrics: {e}")
        return {"expected_return": 0.0, "r_score": 0.0, "kelly_fraction": 0.0}


def calculate_kelly_position_size(kelly_fraction: float, bankroll: float, kelly_fraction_multiplier: float = 0.5,
                                  max_kelly_bet_fraction: float = 0.1, max_bet_amount: float = 100.0) -> float:
    """
    Calculate position size using fractional Kelly criterion.

    Args:
        kelly_fraction: Optimal Kelly fraction (0-1)
        bankroll: Total bankroll for sizing
        kelly_fraction_multiplier: Fraction of Kelly to use (0.5 = half-Kelly)
        max_kelly_bet_fraction: Maximum fraction of bankroll per bet
        max_bet_amount: Absolute maximum bet amount

    Returns:
        Position size in dollars
    """
    if kelly_fraction <= 0:
        return max_bet_amount

    # Apply fractional Kelly (e.g., half-Kelly)
    adjusted_kelly = kelly_fraction * kelly_fraction_multiplier

    # Calculate position size as fraction of bankroll
    kelly_bet_size = bankroll * adjusted_kelly

    # Apply maximum bet fraction constraint
    max_allowed = bankroll * max_kelly_bet_fraction
    kelly_bet_size = min(kelly_bet_size, max_allowed)

    # Apply absolute maximum bet limit
    kelly_bet_size = min(kelly_bet_size, max_bet_amount)

    # Ensure minimum bet size
    kelly_bet_size = max(kelly_bet_size, 1.0)

    return kelly_bet_size
