CXX ?= c++
CPPFLAGS += -Isrc
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Wpedantic
CXXFLAGS += -pthread
BUILD ?= build
ENGINE := $(BUILD)/pbrain-gomoku
SOURCES := src/main.cpp src/search.cpp src/board.cpp
.PHONY: all test clean
all: $(ENGINE)
$(BUILD):
	mkdir -p $@
$(ENGINE): $(SOURCES) src/gomoku.hpp src/forced_reply.hpp src/caro_parry.hpp src/offensive_vcf.hpp src/ray_codes.hpp src/pro_policy.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(SOURCES) -o $@
$(BUILD)/board_test: tests/board_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/board_test.cpp src/board.cpp -o $@
$(BUILD)/search_test: tests/search_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp src/caro_parry.hpp src/offensive_vcf.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/search_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/property_test: tests/property_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/property_test.cpp src/board.cpp -o $@
$(BUILD)/forced_reply_test: tests/forced_reply_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp src/caro_parry.hpp src/offensive_vcf.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/forced_reply_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/replay_trap_probe: tests/replay_trap_probe.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp src/caro_parry.hpp src/offensive_vcf.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/replay_trap_probe.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/offensive_vcf_test: tests/offensive_vcf_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp src/caro_parry.hpp src/offensive_vcf.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/offensive_vcf_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/caro_parry_test: tests/caro_parry_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp src/offensive_vcf.hpp src/caro_parry.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/caro_parry_test.cpp src/board.cpp -o $@
$(BUILD)/ray_codes_test: tests/ray_codes_test.cpp src/gomoku.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/ray_codes_test.cpp -o $@
test: $(BUILD)/caro_parry_test $(BUILD)/offensive_vcf_test $(BUILD)/ray_codes_test $(ENGINE) $(BUILD)/board_test $(BUILD)/search_test $(BUILD)/property_test $(BUILD)/forced_reply_test
	$(BUILD)/caro_parry_test
	$(BUILD)/offensive_vcf_test
	$(BUILD)/ray_codes_test
	$(BUILD)/forced_reply_test
	$(BUILD)/property_test
	$(BUILD)/board_test
	$(BUILD)/search_test
	GOMOKU_ENGINE="$(abspath $(ENGINE))" GOMOKU_OPEN_BUILD="$(abspath $(BUILD))" python3 -m unittest discover -s tests -p '*test*.py' -v
clean:
	$(RM) -r "$(BUILD)"

RENJU_HEADERS := src/renju_budget.hpp src/renju_proof.hpp
$(ENGINE) $(BUILD)/board_test $(BUILD)/search_test $(BUILD)/property_test $(BUILD)/forced_reply_test $(BUILD)/replay_trap_probe $(BUILD)/offensive_vcf_test: $(RENJU_HEADERS)
$(BUILD)/renju_proof_probe: tests/renju_proof_probe.cpp src/board.cpp src/gomoku.hpp $(RENJU_HEADERS) | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/renju_proof_probe.cpp src/board.cpp -o $@
$(BUILD)/renju_proof_guards: tests/renju_proof_guards.cpp src/board.cpp src/gomoku.hpp $(RENJU_HEADERS) | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/renju_proof_guards.cpp src/board.cpp -o $@
.PHONY: renju-proof-test
test: renju-proof-test
renju-proof-test: $(BUILD)/renju_proof_probe $(BUILD)/renju_proof_guards
	$(BUILD)/renju_proof_guards
	python3 tests/test_renju_proof.py $(BUILD)/renju_proof_probe

ROOT_SPLIT_HEADERS := src/root_split_resource.hpp src/root_split_probe.hpp
$(ENGINE) $(BUILD)/search_test $(BUILD)/replay_trap_probe $(BUILD)/offensive_vcf_test: $(ROOT_SPLIT_HEADERS)

$(BUILD)/forced_reply_test $(BUILD)/caro_parry_test: $(ROOT_SPLIT_HEADERS)
$(BUILD)/root_resource_test: tests/root_resource.cpp src/root_split_resource.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $< -o $@
$(BUILD)/threaded_vcf_guards: tests/threaded_vcf_guards.cpp src/search.cpp src/board.cpp src/gomoku.hpp $(ROOT_SPLIT_HEADERS) $(RENJU_HEADERS) src/caro_parry.hpp src/forced_reply.hpp src/offensive_vcf.hpp src/ray_codes.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/threaded_vcf_guards.cpp src/search.cpp src/board.cpp -o $@
.PHONY: root-split-test
test: root-split-test
root-split-test: $(BUILD)/root_resource_test $(BUILD)/threaded_vcf_guards
	$(BUILD)/root_resource_test
	$(BUILD)/threaded_vcf_guards

include tools/renju-openings.mk
test: opening-actors
