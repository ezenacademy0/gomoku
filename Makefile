CXX ?= c++
CPPFLAGS += -Isrc
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Wpedantic
BUILD ?= build
ENGINE := $(BUILD)/pbrain-gomoku
SOURCES := src/main.cpp src/search.cpp src/board.cpp
.PHONY: all test clean
all: $(ENGINE)
$(BUILD):
	mkdir -p $@
$(ENGINE): $(SOURCES) src/gomoku.hpp src/forced_reply.hpp src/pro_policy.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(SOURCES) -o $@
$(BUILD)/board_test: tests/board_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/board_test.cpp src/board.cpp -o $@
$(BUILD)/search_test: tests/search_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/search_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/property_test: tests/property_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/property_test.cpp src/board.cpp -o $@
$(BUILD)/forced_reply_test: tests/forced_reply_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/forced_reply_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/replay_trap_probe: tests/replay_trap_probe.cpp src/search.cpp src/board.cpp src/gomoku.hpp src/forced_reply.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/replay_trap_probe.cpp src/search.cpp src/board.cpp -o $@
test: $(ENGINE) $(BUILD)/board_test $(BUILD)/search_test $(BUILD)/property_test $(BUILD)/forced_reply_test
	$(BUILD)/forced_reply_test
	$(BUILD)/property_test
	$(BUILD)/board_test
	$(BUILD)/search_test
	GOMOKU_ENGINE="$(abspath $(ENGINE))" python3 -m unittest discover -s tests -p '*test*.py' -v
clean:
	$(RM) -r "$(BUILD)"
