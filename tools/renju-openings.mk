# Offline candidate-only negotiated openings; no opponent executable.
PYTHON ?= python3
RULE ?= rif
OPEN_ACTORS := $(BUILD)/opening-actors
.PHONY: opening-actors renju-opening test-renju-openings
opening-actors: $(OPEN_ACTORS)/actors.json
$(OPEN_ACTORS)/actors.json: tools/build_renju_actors.py analysis/rif-policy/rif_actor.cpp analysis/renju-declarations/variant_actor.cpp
	$(PYTHON) -B tools/build_renju_actors.py --cxx "$(CXX)" --output "$(OPEN_ACTORS)"
renju-opening: opening-actors
	@$(PYTHON) -B tools/renju_opening.py "$(RULE)" --build-dir "$(BUILD)"
test-renju-openings: opening-actors $(ENGINE)
	GOMOKU_OPEN_BUILD="$(abspath $(BUILD))" $(PYTHON) -B -m unittest discover -s tests -p 'test_renju_opening_cli.py' -v
