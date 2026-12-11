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
$(ENGINE): $(SOURCES) src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(SOURCES) -o $@
$(BUILD)/board_test: tests/board_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/board_test.cpp src/board.cpp -o $@
$(BUILD)/search_test: tests/search_test.cpp src/search.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/search_test.cpp src/search.cpp src/board.cpp -o $@
$(BUILD)/property_test: tests/property_test.cpp src/board.cpp src/gomoku.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/property_test.cpp src/board.cpp -o $@
test: $(ENGINE) $(BUILD)/board_test $(BUILD)/search_test $(BUILD)/property_test
	$(BUILD)/property_test
	$(BUILD)/board_test
	$(BUILD)/search_test
	GOMOKU_ENGINE="$(abspath $(ENGINE))" python3 -m unittest discover -s tests -p '*test*.py' -v
clean:
	$(RM) -r "$(BUILD)"
