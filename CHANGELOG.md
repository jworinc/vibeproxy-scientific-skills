# Change Log - Vibeproxy Scientific Skills Integration

> **Version**: 0.1.0
> **Date**: 2026-02-28

---

## [0.1.0] - 2026-02-28

### Added
- **Vibeproxy Configuration Layer** (`config.py`)
  - Unified API key management
  - Model alias mapping (vibeproxy → original)
  - Default models per skill type
  - Configuration validation

- **Migration Script** (`migrate_skill.py`)
  - OpenRouter → vibeproxy migration for 7 representative skills
  - Pattern-based replacement (API keys, model prefixes)
  - Batch migration support

- **Test Script** (`test_migration.py`)
  - Perplexity search test
  - Image generation test
  - Brainstorming test

- **Documentation**
  - Comprehensive README.md
  - Migration guide
  - Usage examples
  - Troubleshooting

### Changed
- **Model prefixes**: `openrouter/` → `vibeproxy/`
- **API key env var**: `OPENROUTER_API_KEY` → `VIBEPROXY_API_KEY`
- **Base URL**: OpenRouter endpoints → Vibeproxy endpoints

### Migrated Skills
- `perplexity-search` → Vibeproxy Perplexity Sonar Pro
- `generate-image` → Vibeproxy FLUX.2 Pro
- `scientific-brainstorming` → Vibeproxy Claude Opus 4.6
- `hypothesis-generation` → Vibeproxy GPT-5.2
- `peer-review` → Vibeproxy Claude Sonnet 4.5
- `literature-search` → Vibeproxy Gemini 3 Pro High
- `scientific-writing` → Vibeproxy GLM-4.7

### Fixed
- Configuration validation warnings
- Migration script error handling

### Known Issues
- Only 7 of 15 LLM skills migrated (Phase 1)
- Database/API-based skills not tested (no changes needed)

---

## [0.2.0] - Planned (Week 2-3)

### To Add
- Migrate remaining 8 LLM skills
- Add configuration file support (~/.vibeproxy/config.yaml)
- Implement dual-mode (OpenRouter + vibeproxy toggle)

### To Improve
- Add more test cases
- Improve error messages
- Add rollback capability

---

## [0.3.0] - Planned (Week 4)

### To Add
- Comprehensive test suite
- Performance benchmarking
- Cost tracking dashboard
- Real-time monitoring

### To Improve
- Model routing optimization
- Caching strategies
- Rate limiting
