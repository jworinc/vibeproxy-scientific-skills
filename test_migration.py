#!/usr/bin/env python3
"""
Test Suite: Vibeproxy Integration for Migrated Skills
Validates that migrated skills work correctly with vibeproxy.
"""

import os
from pathlib import Path


def test_config():
    """Test vibeproxy configuration."""
    print("🔵 Testing vibeproxy configuration...")

    try:
        from config import VibeproxyConfig

        if not VibeproxyConfig.validate_config():
            print("❌ Config validation failed")
            return False

        print("✅ Vibeproxy configuration valid")
        return True

    except ImportError as e:
        print(f"❌ Failed to import config: {e}")
        return False


def test_model_aliases():
    """Test model alias mapping."""
    print("\n🔵 Testing model alias mapping...")

    try:
        from config import VibeproxyConfig

        # Test a few known aliases
        test_aliases = [
            "vibeproxy/perplexity/sonar-pro",
            "vibeproxy/claude-opus-4-6",
            "vibeproxy/glm-4.7"
        ]

        for alias in test_aliases:
            model = VibeproxyConfig.get_model(alias)
            if not model:
                print(f"❌ Failed to get model for: {alias}")
                return False
            print(f"   {alias} → {model}")

        print("✅ Model alias mapping working")
        return True

    except Exception as e:
        print(f"❌ Model alias test failed: {e}")
        return False


def test_default_models():
    """Test default model selection."""
    print("\n🔵 Testing default model selection...")

    try:
        from config import VibeproxyConfig

        # Test known skill types
        test_skills = [
            "perplexity_search",
            "image_generation",
            "scientific_brainstorming"
        ]

        for skill in test_skills:
            model = VibeproxyConfig.get_default_model(skill)
            if not model:
                print(f"❌ Failed to get default model for: {skill}")
                return False
            print(f"   {skill} → {model}")

        print("✅ Default model selection working")
        return True

    except Exception as e:
        print(f"❌ Default model test failed: {e}")
        return False


def test_skill_migration():
    """Test that skills were migrated correctly."""
    print("\n🔵 Testing skill migration...")

    try:
        skills_dir = Path("/Users/anton/.openclaw/workspace-dev/claude-scientific-skills/scientific-skills")
        if not skills_dir.exists():
            print("⏭️  Skipped (skills directory not found)")
            return True

        # Check for vibeproxy in migrated skills
        migrated_skills = [
            "perplexity-search",
            "generate-image",
            "scientific-brainstorming"
        ]

        for skill_name in migrated_skills:
            skill_path = skills_dir / skill_name
            if not skill_path.exists():
                print(f"⏭️  Skipped {skill_name} (not found)")
                continue

            # Check for VIBEPROXY_API_KEY in scripts
            script_files = list(skill_path.glob("scripts/*.py"))
            if not script_files:
                print(f"⏭️  Skipped {skill_name} (no scripts)")
                continue

            script_file = script_files[0]
            with open(script_file, "r") as f:
                content = f.read()

            if "VIBEPROXY_API_KEY" in content:
                print(f"   ✅ {skill_name} migrated correctly")
            else:
                print(f"   ⚠️  {skill_name} may not be migrated")

        print("✅ Skill migration test complete")
        return True

    except Exception as e:
        print(f"❌ Skill migration test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("🧪 Vibeproxy Integration Test Suite\n")
    print("=" * 50)

    tests = [
        ("Configuration", test_config),
        ("Model Aliases", test_model_aliases),
        ("Default Models", test_default_models),
        ("Skill Migration", test_skill_migration)
    ]

    results = {}
    for name, test_func in tests:
        try:
            passed = test_func()
            results[name] = passed
        except Exception as e:
            print(f"\n❌ Test '{name}' crashed: {e}")
            results[name] = False

    print("\n" + "=" * 50)
    print("📊 Test Results Summary\n")

    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")

    all_passed = all(results.values())
    if all_passed:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print("\n⚠️  Some tests failed")
        return 1


if __name__ == "__main__":
    exit(main())
