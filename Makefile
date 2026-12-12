# BOF3 workspace front door. Each member is a standalone Git checkout managed by
# tools/workspace.py (zero submodules) and builds in its own repository with shared Cargo cache.

SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.DELETE_ON_ERROR:
MAKEFLAGS += --no-builtin-rules
.DEFAULT_GOAL := help

DECOMP := decomp
PORT := port
STATUS := status
WIKI := wiki
PLAYER := player
TOOLS := bof3-tools
BUILD_DIR := build
CARGO_DIR := $(CURDIR)/$(BUILD_DIR)/cargo

# The disc and archive command the disc targets use; `make build-tools` builds it.
BOF3_CLI ?= $(CARGO_DIR)/release/bof3

# Options of decomp/tools/setup.sh. --dev adds Ruff and pytest, which `format CHECK=1` and `test` need.
SETUP_ARGS ?= --dev

# Job count handed to decomp: an explicit JOBS= wins, then `make -j N`, then every core.
DEFAULT_JOBS := $(shell nproc 2>/dev/null || echo 4)
ifneq (,$(filter -j%,$(MAKEFLAGS)))
JOBS ?= $(patsubst -j%,%,$(filter -j%,$(MAKEFLAGS)))
endif
JOBS := $(or $(JOBS),$(DEFAULT_JOBS))

GAME = $(MAKE) -C $(DECOMP) JOBS=$(JOBS) BOF3_CLI=$(BOF3_CLI)
PORT_DECOMP_ARGS = $(if $(wildcard $(DECOMP)/cmake/native.cmake),BOF3_DECOMP_DIR=$(abspath $(DECOMP)),)

.PHONY: help status sync init-all init-game init-port init-tools init-player init-status init-wiki setup doctor \
  build build-game build-port build-tools build-player build-player-gui build-status build-wiki \
  check check-all check-game check-game-free check-port check-tools check-player check-status check-wiki \
  test format clean distclean verify-disc archives disc verify progress publish

help: ## List the targets (default).
	@echo "BOF3 workspace front door: $(CURDIR)"
	@awk -F':.*## ' '/^[a-z-]+:.*## /{printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo "Variables: JOBS=N (parallel jobs), SETUP_ARGS=... (setup.sh options, default --dev), CHECK=1 (format: verify only), BOF3_CLI=<path> (the bof3 command)."
	@echo "From a disc to a matching disc: setup, build-tools, check-game, archives, disc; or verify PREVIOUS_PIN=<accepted-decomp-revision> for all of it."

init-all: ## Clone all missing member repositories onto main.
	@python3 tools/workspace.py init all

init-game: ## Clone bof3-decomp onto main.
	@python3 tools/workspace.py init decomp

init-port: ## Clone bof3-decomp-port onto main.
	@python3 tools/workspace.py init port

init-tools: ## Clone bof3-tools onto main.
	@python3 tools/workspace.py init tools

init-player: ## Clone bof3-player onto main.
	@python3 tools/workspace.py init player

init-status: ## Clone bof3-status onto main.
	@python3 tools/workspace.py init status

init-wiki: ## Clone bof3-wiki onto main.
	@python3 tools/workspace.py init wiki

status: ## Show branch, SHA and cleanliness of each workspace checkout.
	@python3 tools/workspace.py status

sync: ## Fast-forward all clean member checkouts on main.
	@python3 tools/workspace.py sync all

setup: init-game ## Install the decomp toolchain, extract the disc, configure CMake.
	$(GAME) setup SETUP_ARGS="$(SETUP_ARGS)"

doctor: ## Report the missing host tools.
	@sh tools/doctor.sh

build: ## Build the game, port, tools, both players and the status page (not the wiki).
	$(MAKE) $(if $(filter -j%,$(MAKEFLAGS)),,-j$(JOBS)) JOBS=$(JOBS) build-tools build-player build-player-gui build-game build-port build-status

build-game: init-game ## Build decomp's game images with CMake.
	$(GAME) build

build-port: init-port ## Build the native PC port (bof3 and bof3-chocolate), wiring decomp/ if present.
	$(MAKE) -C $(PORT) build $(PORT_DECOMP_ARGS) JOBS=$(JOBS)

build-tools: init-tools ## Build bof3 and bof3-edit into build/cargo and stage them in bin/.
	$(MAKE) -C $(TOOLS) build CARGO_TARGET_DIR="$(CARGO_DIR)"
	@mkdir -p bin && ln -sfn ../$(BUILD_DIR)/cargo/release/bof3 bin/bof3 && ln -sfn ../$(BUILD_DIR)/cargo/release/bof3-edit bin/bof3-edit

build-player: init-player ## Build the player CLI and terminal interface.
	$(MAKE) -C $(PLAYER) build-cli CARGO_TARGET_DIR="$(CARGO_DIR)"
	@mkdir -p bin $(BUILD_DIR) && cp $(PLAYER)/data/bof3-names.json $(BUILD_DIR)/ && ln -sfn ../$(BUILD_DIR)/cargo/release/bof3player bin/bof3player && ln -sfn ../$(BUILD_DIR)/cargo/release/bof3player-tui bin/bof3player-tui

build-player-gui: init-player ## Build the graphical player.
	$(MAKE) -C $(PLAYER) build-gui CARGO_TARGET_DIR="$(CARGO_DIR)"
	@mkdir -p bin $(BUILD_DIR) && cp $(PLAYER)/data/bof3-names.json $(BUILD_DIR)/ && ln -sfn ../$(BUILD_DIR)/cargo/release/bof3player-gui bin/bof3player-gui

build-status: init-status ## Build the status page.
	$(MAKE) -C $(STATUS) build

build-wiki: init-wiki ## Build the wiki.
	$(MAKE) -C $(WIKI) build

# The shared documentation and configuration the root itself owns.
test: ## Run the workspace tests (workspace sync, pull-request and release checks).
	python3 -m unittest discover -s tests

format: ## Format shared docs and config with dprint; CHECK=1 only verifies.
	@command -v dprint >/dev/null 2>&1 || { echo "make: dprint is not installed. Run: bash tools/install/dprint.sh (then put ~/.local/bin on PATH)" >&2; exit 1; }
	dprint $(if $(filter 1,$(CHECK)),check,fmt)

# Needs dprint, Node, Python and Chrome; not the game or Rust toolchains.
check: init-wiki ## The workspace gate: shared docs and config, tests, and the wiki.
	$(MAKE) format CHECK=1
	$(MAKE) test
	$(MAKE) -C $(WIKI) check

check-game: init-game ## Build every game image and compare each with retail (needs the disc).
	$(GAME) check

# The decomp gate without a disc: after `make setup SETUP_ARGS="--dev --no-payloads --no-sdk"`.
check-game-free: init-game ## Run the decomp gate that needs no disc.
	$(GAME) gate

check-port: init-port ## Run the native port check suite.
	$(MAKE) -C $(PORT) check $(PORT_DECOMP_ARGS) JOBS=$(JOBS)

check-tools: init-tools ## Check bof3-tools.
	$(MAKE) -C $(TOOLS) check CARGO_TARGET_DIR="$(CARGO_DIR)"

check-player: init-player ## Check the player.
	$(MAKE) -C $(PLAYER) check CARGO_TARGET_DIR="$(CARGO_DIR)"

check-status: init-status ## Check the status page.
	$(MAKE) -C $(STATUS) check

check-wiki: init-wiki ## Check the wiki.
	$(MAKE) -C $(WIKI) check

# Without an extracted disc the game gate is the disc-free one.
check-all: ## Check the workspace and every project.
	$(MAKE) check $(if $(wildcard $(DECOMP)/build/disc/BIN),check-game,check-game-free) check-port check-tools check-player check-status

# The disc chain, in order: your dump, the built images, the repacked archives, the rebuilt disc.
verify-disc: init-game ## Check your disc dump and its extracted files against the manifest.
	$(GAME) verify-disc

archives: build-tools ## Repack every EMI archive with the built images in place.
	$(GAME) archives

disc: build-tools ## Rebuild the disc in decomp/build/disc-rebuild; compare every file and both tracks.
	$(GAME) disc

verify: ## Check images and markers, compare matches to PREVIOUS_PIN, then rebuild the disc.
	@cd "$(DECOMP)" && sh "$(CURDIR)/tools/verify-release.sh" --check-base "$${PREVIOUS_PIN:-}"
	$(MAKE) build-tools
	cd "$(DECOMP)" && PATH="$$PWD/.venv/bin:$$PATH" BOF3_CLI="$(BOF3_CLI)" sh "$(CURDIR)/tools/verify-release.sh" "$$PREVIOUS_PIN"

progress: init-game ## Write the progress report, decomp/build/report.json.
	$(GAME) report

publish: progress ## Upload the report to the status site and start its deploy.
	gh release upload progress $(DECOMP)/build/report.json --clobber -R raulcorreia7/bof3-status
	gh workflow run deploy.yml -R raulcorreia7/bof3-status

# Members that are not checked out are skipped.
clean: ## Remove build output of the game, status and wiki; keep the disc, venv and Rust builds.
	@for m in $(DECOMP) $(STATUS) $(WIKI); do [ ! -f $$m/Makefile ] || $(MAKE) -C $$m clean; done
	rm -rf $(BUILD_DIR)/extract $(CARGO_DIR)/tmp tools/__pycache__ tests/__pycache__

distclean: clean ## Also remove CMake, the venvs, node_modules and the Rust builds.
	@for m in $(DECOMP) $(PORT) $(STATUS) $(WIKI); do [ ! -f $$m/Makefile ] || $(MAKE) -C $$m distclean; done
	@[ ! -f $(TOOLS)/Makefile ] || $(MAKE) -C $(TOOLS) distclean CARGO_TARGET_DIR="$(CARGO_DIR)"
	@[ ! -f $(PLAYER)/Makefile ] || $(MAKE) -C $(PLAYER) distclean CARGO_TARGET_DIR="$(CARGO_DIR)"
	rm -rf $(CARGO_DIR)
