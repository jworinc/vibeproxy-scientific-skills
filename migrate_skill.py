#!/usr/bin/env python3
"""
Migration Script: OpenRouter → Vibeproxy for Scientific Skills
Automatically replaces OpenRouter configuration with vibeproxy in skill code.
"""

import os
import re
from pathlib import Path


def migrate_openrouter_to_vibeproxy(skill_path: Path) -> bool:
    """Replace OpenRouter configuration with vibeproxy in skill code."""

    script_files = list(skill_path.glob("scripts/*.py"))
    if not script_files:
        print(f"   No scripts found in {skill_path}")
        return False

    migrated_files = []

    for script_file in script_files:
        print(f"   Processing: {script_file.name}")

        with open(script_file, "r") as f:
            content = f.read()

        # Pattern 1: Replace OPENROUTER_API_KEY environment variable
        original_content = content
        content = re.sub(
            r'os\.getenv\(["\']OPENROUTER_API_KEY["\']\)',
            'os.getenv("VIBEPROXY_API_KEY")',
            content
        )

        if content != original_content:
            migrated_files.append(script_file)

        # Pattern 2: Replace openrouter/ model prefixes
        content = re.sub(
            r'"openrouter/perplexity/([^"]+)"',
            r'"vibeproxy/perplexity/\1"',
            content
        )

        # Pattern 3: Replace openrouter/claude models
        content = re.sub(
            r'"openrouter/claude-([^"]+)"',
            r'"vibeproxy/claude-\1"',
            content
        )

        # Pattern 4: Replace openrouter/gpt models
        content = re.sub(
            r'"openrouter/gpt-([^"]+)"',
            r'"vibeproxy/gpt-\1"',
            content
        )

        # Pattern 5: Replace openrouter/gemini models
        content = re.sub(
            r'"openrouter/gemini-([^"]+)"',
            r'"vibeproxy/gemini-\1"',
            content
        )

        # Write back
        with open(script_file, "w") as f:
            f.write(content)

    return len(migrated_files) > 0


def main():
    """Run migration on all skills in directory."""

    # List of LLM-based skills to migrate
    llm_skills = [
        "perplexity-search",
        "generate-image",
        "scientific-brainstorming",
        "hypothesis-generation",
        "peer-review",
        "literature-search",
        "scientific-writing"
    ]

    print("🔵 Migrating LLM-based skills from OpenRouter to vibeproxy...\n")

    skills_dir = Path("/Users/anton/.openclaw/workspace-dev/claude-scientific-skills/scientific-skills")
    if not skills_dir.exists():
        print(f"❌ Skills directory not found: {skills_dir}")
        print(f"   Clone with: git clone https://github.com/K-Dense-AI/claude-scientific-skills.git")
        return

    migrated_count = 0
    for skill_name in llm_skills:
        skill_path = skills_dir / skill_name
        if skill_path.exists():
            print(f"📦 {skill_name}")
            if migrate_openrouter_to_vibeproxy(skill_path):
                migrated_count += 1
        else:
            print(f"⏭️  Skipped (no changes or not found)")

    print(f"\n✅ Migrated {migrated_count} skills to vibeproxy")
    print(f"\nNext steps:")
    print(f"   1. Set VIBEPROXY_API_KEY environment variable")
    print(f"   2. Test migrated skills with test_migration.py")


if __name__ == "__main__":
    main()
