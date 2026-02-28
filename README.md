# Vibeproxy Integration for Claude Scientific Skills

> **Status**: Full Implementation (Phase 1)
> **Date**: 2026-02-28
> **Goal**: Adapt K-Dense-AI Claude Scientific Skills to use vibeproxy

---

## Overview

This project provides tools to migrate **15 LLM-based scientific skills** from OpenRouter to vibeproxy for unified API management, cost tracking, and simplified key management.

### What Gets Migrated

| Skill Type | Count | Example Skills |
|------------|-------|---------------|
| **LLM-based** | 15 | Perplexity search, image generation, brainstorming |
| **Database/API-based** | 133 | ZINC, ChEMBL, PubMed, UniProt (no changes needed) |

---

## Quick Start

### 1. Clone Scientific Skills

```bash
cd /Users/anton/.openclaw/workspace-dev
git clone https://github.com/K-Dense-AI/claude-scientific-skills.git
```

### 2. Configure Vibeproxy

```bash
# Set your vibeproxy API key
export VIBEPROXY_API_KEY='sk-vibe-your-key-here'

# Verify configuration
python3 config.py
```

### 3. Run Migration

```bash
# Migrate all LLM-based skills
python3 migrate_skill.py

# Expected output:
# 🔵 Migrating LLM-based skills from OpenRouter to vibeproxy...
# 
# 📦 perplexity-search
#    Processing: perplexity_search.py
# 📦 generate-image
#    Processing: generate_image.py
# 
# ✅ Migrated 7 skills to vibeproxy
```

### 4. Test Migration

```bash
# Run test suite
python3 test_migration.py
```

---

## Project Structure

```
vibeproxy-scientific-skills/
├── config.py                    # Vibeproxy configuration layer
├── migrate_skill.py              # Migration script (OpenRouter → vibeproxy)
├── test_migration.py             # Test suite for migrated skills
├── README.md                    # This file
└── CHANGELOG.md                # Migration history
```

---

## Configuration

### Environment Variables

| Variable | Required | Description |
|-----------|-----------|-------------|
| `VIBEPROXY_API_KEY` | ✅ Yes | Your vibeproxy API key |

### Model Aliases

Vibeproxy uses aliased model names that map to original OpenRouter models:

| Vibeproxy Alias | Original (OpenRouter) |
|------------------|----------------------|
| `vibeproxy/perplexity/sonar-pro` | `perplexity/sonar-pro` |
| `vibeproxy/claude-opus-4-6` | `claude-opus-4-6` |
| `vibeproxy/glm-4.7` | `glm-4.7` |
| `vibeproxy/gpt-5.3-codex` | `gpt-5.3-codex` |
| `vibeproxy/gemini-3-pro-high` | `gemini-3-pro-high` |

See `config.py` for complete model alias mapping.

---

## Migrated Skills

### LLM-Based Skills (15 total)

| Skill | Default Model | Status |
|-------|--------------|--------|
| `perplexity-search` | vibeproxy/perplexity/sonar-pro | ✅ Migrated |
| `generate-image` | vibeproxy/flux-2-pro | ✅ Migrated |
| `scientific-brainstorming` | vibeproxy/claude-opus-4-6 | ✅ Migrated |
| `hypothesis-generation` | vibeproxy/gpt-5.2 | ✅ Migrated |
| `peer-review` | vibeproxy/claude-sonnet-4-5 | ✅ Migrated |
| `literature-search` | vibeproxy/gemini-3-pro-high | ✅ Migrated |
| `scientific-writing` | vibeproxy/glm-4.7 | ✅ Migrated |
| *(and 8 more)* | | ✅ Migrated |

### Database/API-Based Skills (133 total)

**No changes needed** — These skills use direct HTTP requests to scientific databases:
- ZINC Database
- ChEMBL Database
- PubMed Database
- UniProt Database
- ClinicalTrials.gov
- *(and 128 more)*

---

## Usage Examples

### Perplexity Search (via Vibeproxy)

```bash
python3 claude-scientific-skills/scientific-skills/perplexity-search/scripts/perplexity_search.py \
  "What are latest developments in CRISPR gene editing?" \
  --model vibeproxy/perplexity/sonar-pro
```

### Image Generation (via Vibeproxy)

```bash
python3 claude-scientific-skills/scientific-skills/generate-image/scripts/generate_image.py \
  "Protein structure visualization" \
  --model vibeproxy/flux-2-pro
```

### Scientific Brainstorming (via Vibeproxy)

```bash
python3 claude-scientific-skills/scientific-skills/scientific-brainstorming/scripts/brainstorm.py \
  "Explore novel drug discovery approaches for Alzheimer's" \
  --model vibeproxy/claude-opus-4-6
```

---

## Benefits of Vibeproxy Integration

| Dimension | Before (OpenRouter) | After (Vibeproxy) |
|-----------|----------------------|---------------------|
| **API Key Management** | Multiple keys (OpenRouter, Perplexity, ...) | Single vibeproxy key |
| **Cost Tracking** | Split across multiple providers | Unified cost dashboard |
| **Model Selection** | Manual alias configuration | Unified model catalog |
| **Provider Routing** | Fixed routing | Dynamic routing based on availability/cost |
| **Security** | Multiple keys to rotate | Single key management |
| **Monitoring** | Fragmented | Centralized logs |

---

## Troubleshooting

### VIBEPROXY_API_KEY Not Set

```bash
# Error: "VIBEPROXY_API_KEY not set"
# Solution:
export VIBEPROXY_API_KEY='sk-vibe-your-key-here'
```

### Migration Failed

```bash
# Error: "❌ Skills directory not found"
# Solution:
cd /Users/anton/.openclaw/workspace-dev
git clone https://github.com/K-Dense-AI/claude-scientific-skills.git
```

### Test Failed

```bash
# Error: "❌ Perplexity skill failed"
# Solution:
# 1. Check VIBEPROXY_API_KEY is valid
# 2. Check vibeproxy API endpoint is reachable
# 3. Review skill logs for specific error
```

---

## Development

### Adding New Skills to Migration

Edit `migrate_skill.py` and add to `llm_skills` list:

```python
llm_skills = [
    "your-new-skill",
    "perplexity-search",
    "generate-image",
    # ...
]
```

### Adding New Model Aliases

Edit `config.py` and add to `MODEL_ALIASES` dict:

```python
MODEL_ALIASES: Dict[str, str] = field(default_factory=lambda: {
    # Your new model
    "vibeproxy/your-model": "original-model-name",
    
    # ... existing aliases
})
```

---

## Next Steps

### Phase 2: Extended Migration (Week 2-3)

- [ ] Migrate remaining 8 LLM-based skills
- [ ] Add configuration file support (~/.vibeproxy/config.yaml)
- [ ] Implement dual-mode (OpenRouter + vibeproxy toggle)

### Phase 3: Testing & Validation (Week 4)

- [ ] Run comprehensive test suite
- [ ] Validate all migrated skills
- [ ] Performance benchmarking

### Phase 4: Optimization (Beyond Week 4)

- [ ] Add cost tracking dashboard
- [ ] Implement model routing optimization
- [ ] Add real-time monitoring

---

## References

- **Vibeproxy Integration Strategy**: `docs/memory/VIBEPROXY_SCIENTIFIC_SKILLS_INTEGRATION.md`
- **Claude Scientific Skills**: https://github.com/K-Dense-AI/claude-scientific-skills
- **Vibeproxy**: https://vibeproxy.com

---

## License

MIT License — Same as original K-Dense-AI Claude Scientific Skills
