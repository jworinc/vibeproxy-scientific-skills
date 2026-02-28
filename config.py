#!/usr/bin/env python3
"""
Vibeproxy Configuration Layer for Claude Scientific Skills
Provides unified API management for all LLM-based skills.
"""

import os
from typing import Optional, Dict
from dataclasses import dataclass, field


@dataclass
class VibeproxyConfig:
    """Unified vibeproxy configuration for scientific skills."""

    # Vibeproxy API settings
    VIBEPROXY_API_KEY: Optional[str] = os.getenv("VIBEPROXY_API_KEY")
    VIBEPROXY_BASE_URL: str = "https://api.vibeproxy.com/v1"
    VIBEPROXY_PROVIDER: str = "vibeproxy"

    # Model aliases (vibeproxy → original OpenRouter format)
    MODEL_ALIASES: Dict[str, str] = field(default_factory=lambda: {
        # Perplexity models
        "vibeproxy/perplexity/sonar-pro": "perplexity/sonar-pro",
        "vibeproxy/perplexity/sonar-pro-search": "perplexity/sonar-pro-search",
        "vibeproxy/perplexity/sonar-reasoning-pro": "perplexity/sonar-reasoning-pro",

        # Claude models
        "vibeproxy/claude-opus-4-6": "claude-opus-4-6",
        "vibeproxy/claude-sonnet-4-5": "claude-sonnet-4-5",
        "vibeproxy/claude-haiku-4-5": "claude-haiku-4-5",

        # GLM models
        "vibeproxy/glm-4.7": "glm-4.7",
        "vibeproxy/glm-4.6": "glm-4.6",

        # GPT models
        "vibeproxy/gpt-5.3-codex": "gpt-5.3-codex",
        "vibeproxy/gpt-5.2": "gpt-5.2",

        # Gemini models
        "vibeproxy/gemini-3-pro-high": "gemini-3-pro-high",
        "vibeproxy/gemini-3-pro": "gemini-3-pro",

        # FLUX models
        "vibeproxy/flux-2-pro": "flux-2-pro"
    })

    # Default models per skill type
    DEFAULT_MODELS: Dict[str, str] = field(default_factory=lambda: {
        "perplexity_search": "vibeproxy/perplexity/sonar-pro",
        "image_generation": "vibeproxy/flux-2-pro",
        "scientific_brainstorming": "vibeproxy/claude-opus-4-6",
        "hypothesis_generation": "vibeproxy/gpt-5.2",
        "peer_review": "vibeproxy/claude-sonnet-4-5",
        "generate_image": "vibeproxy/flux-2-pro",
        "literature_search": "vibeproxy/gemini-3-pro-high",
        "technical_writing": "vibeproxy/glm-4.7"
    })

    @classmethod
    def get_model(cls, vibeproxy_alias: str) -> str:
        """Convert vibeproxy alias to model name for logging."""
        return cls.MODEL_ALIASES.get(vibeproxy_alias, vibeproxy_alias)

    @classmethod
    def get_base_url(cls) -> str:
        """Get vibeproxy base URL."""
        return cls.VIBEPROXY_BASE_URL

    @classmethod
    def validate_config(cls) -> bool:
        """Validate vibeproxy configuration."""
        if not cls.VIBEPROXY_API_KEY:
            print("⚠️  VIBEPROXY_API_KEY not set")
            print("   Set with: export VIBEPROXY_API_KEY='sk-vibe-your-key-here'")
            return False

        print(f"✅ Vibeproxy configuration valid")
        print(f"   Base URL: {cls.VIBEPROXY_BASE_URL}")
        print(f"   Provider: {cls.VIBEPROXY_PROVIDER}")
        return True

    @classmethod
    def get_default_model(cls, skill_name: str) -> str:
        """Get default model for a specific skill."""
        return cls.DEFAULT_MODELS.get(skill_name, "vibeproxy/glm-4.7")


# CLI for validation
if __name__ == "__main__":
    if VibeproxyConfig.validate_config():
        print("\n🎉 Vibeproxy configuration ready!")
        print(f"\nSample usage:")
        print(f"  python3 scripts/perplexity_search.py \"query\" --model {VibeproxyConfig.get_default_model('perplexity_search')}")
        print(f"  python3 scripts/generate_image.py \"prompt\" --model {VibeproxyConfig.get_default_model('image_generation')}")
