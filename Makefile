OMP_SKILLS := $(HOME)/.omp/agent/skills
CLAUDE_SKILLS := $(HOME)/.claude/skills
SKILLS := $(notdir $(patsubst %/,%,$(wildcard skills/*/)))
OMP_AGENTS := $(HOME)/.omp/agent/agents
CLAUDE_AGENTS := $(HOME)/.claude/agents
AGENTS := $(notdir $(wildcard agents/*.md))

.PHONY: install install-claude uninstall test check typecheck check-visual link-agents

# the `arbiter` command on PATH (editable: it runs this checkout) plus the skills for omp
install:
	uv tool install --force --editable "$(CURDIR)"
	@if command -v npm >/dev/null; then npm ci --prefix skills/visual-report/renderer --omit=dev --silent; else echo "visual-report: npm not found, renderer dependencies skipped (needs Node 22+)"; fi
	@$(MAKE) --no-print-directory link DIR="$(OMP_SKILLS)"
	@$(MAKE) --no-print-directory link-agents DIR="$(OMP_AGENTS)"

# also expose the skills to Claude Code (omp reads ~/.claude/skills too when skills.enableClaudeUser is on)
install-claude:
	@$(MAKE) --no-print-directory link DIR="$(CLAUDE_SKILLS)"
	@$(MAKE) --no-print-directory link-agents DIR="$(CLAUDE_AGENTS)"

link:
	@mkdir -p "$(DIR)"
	@for s in $(SKILLS); do \
	  dst="$(DIR)/$$s"; \
	  if [ -e "$$dst" ] && [ ! -L "$$dst" ]; then \
	    echo "arbiter: $$dst exists and is not a symlink"; exit 1; \
	  fi; \
	  ln -sfn "$(CURDIR)/skills/$$s" "$$dst"; \
	  echo "linked $$dst"; \
	done

link-agents:
	@mkdir -p "$(DIR)"
	@for a in $(AGENTS); do \
	  dst="$(DIR)/$$a"; \
	  if [ -e "$$dst" ] && [ ! -L "$$dst" ]; then \
	    echo "arbiter: $$dst exists and is not a symlink"; exit 1; \
	  fi; \
	  ln -sfn "$(CURDIR)/agents/$$a" "$$dst"; \
	  echo "linked $$dst"; \
	done

uninstall:
	-uv tool uninstall arbiter
	@for l in $(OMP_SKILLS)/* $(CLAUDE_SKILLS)/* $(OMP_AGENTS)/* $(CLAUDE_AGENTS)/*; do \
	  if [ -L "$$l" ]; then \
	    case "$$(readlink "$$l")" in "$(CURDIR)/skills/"*|"$(CURDIR)/agents/"*) rm "$$l"; echo "removed $$l";; esac; \
	  fi; \
	done

test:
	uv run pytest -q

# mypy and ty, as in ../mint; each rule detector is its own module named `check`, so mypy sees them one at a time
typecheck:
	uv run mypy
	ls rulebook/python/*/check.py | xargs -P 8 -I {} uv run mypy --follow-imports=silent --cache-dir=.mypy_cache/rules/{} {}
	uv run ty check

check:
	uv run ruff check arbiter tests rulebook
	uv run ruff format --check arbiter tests rulebook
	$(MAKE) --no-print-directory typecheck
	uv run pytest -q
	uv run python rulebook/replay.py
	@$(MAKE) --no-print-directory check-visual

# the visual-report renderer (Node)
check-visual:
	@if command -v npm >/dev/null; then cd skills/visual-report/renderer && npm ci --silent && node --test "test/*.test.mjs"; else echo "visual-report: npm not found, renderer tests skipped (needs Node 22+)"; fi
