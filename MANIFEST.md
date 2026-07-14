# Project Manifest — Saturday Morning Engine

<!--
This is the single source of truth for which Slipstream library contents
are ACTIVE in this project. Read this file at the start of every session.

Project: Saturday Morning Engine (SME) — opinionated 2D/2.5D game engine
targeting a "Saturday morning cartoon" aesthetic (Cuphead-adjacent staging,
Scott Pilgrim-adjacent readability). Rust engine core + Lua gameplay scripting.
Status: Pre-code planning phase. No source code exists yet.
Canonical docs: slipperystream/docs/planning/ (scope.md is authoritative on scope)
-->

## Active Personas

- gameplay_engineer (packs/gamedev)
- game_designer (packs/gamedev)
- producer (packs/gamedev)

## Constitution Stack

- slipstream/core/constitution/BASE_CONSTITUTION.md (supreme — always active)
- slipstream/packs/gamedev/constitution/roles/gameplay_engineer_constitution.md (gameplay_engineer only)
- slipstream/packs/gamedev/constitution/roles/game_designer_constitution.md (game_designer only)
- slipstream/packs/gamedev/constitution/roles/producer_constitution.md (producer only)

## Active Skills

- slipstream/core/skills/* (default — always active)
- slipstream/packs/gamedev/skills/balance_tuning.md

## Capability Map

- web_research -> WebSearch + WebFetch (Claude Code)
- file_read -> Read tool (Claude Code)
- file_write -> Write + Edit tools (Claude Code)
- codebase_search -> Grep + Glob tools (Claude Code)
- code_execution -> Bash + PowerShell tools (Claude Code)
- version_control -> git via shell (Claude Code)
- issue_tracking -> not available
- design_lookup -> not available
- data_query -> not available
- sfx_generation -> snessfx MCP server (SNESSFX/, project-scope .mcp.json)
- communication -> not available (Gmail MCP connected but unauthenticated)

## Deployment

- Host: Claude Code (Windows 11, PowerShell primary)
- Tier-A hooks enabled: credential_guard, destructive_bash_guard
- Hook scripts: .claude/hooks/credential_guard.py, .claude/hooks/destructive_bash_guard.py

## Project State

- State file: STATE.md
