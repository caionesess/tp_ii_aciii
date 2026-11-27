CXX = g++
CXXFLAGS = -O3 -std=c++17 -march=native -Wall -Wextra

GEM5_PATH ?= /home/caioneses/TP_ACIII/gem5-src
M5_INC = $(GEM5_PATH)/include
M5_LIB = $(GEM5_PATH)/util/m5/build/x86/out

all: bench_native bench_gem5

bench_native: src/benchmark.cpp
	$(CXX) $(CXXFLAGS) src/benchmark.cpp -o bench_native

bench_gem5: src/benchmark.cpp
	$(CXX) -O3 -std=c++17 -march=x86-64 -DUSE_GEM5 -I$(M5_INC) src/benchmark.cpp -L$(M5_LIB) -lm5 -o bench_gem5

clean:
	rm -f bench_native bench_gem5
