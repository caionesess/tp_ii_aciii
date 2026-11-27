#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <random>
#include <string>
#include <vector>
#include <sys/mman.h>
#include <unistd.h>

#ifdef USE_GEM5
#include <gem5/m5ops.h>
#endif

constexpr size_t HUGE_PAGE_SIZE = 2 * 1024 * 1024;
constexpr size_t BASE_PAGE_SIZE = 4096;

struct Config {
    size_t vocab_size = 25000;
    size_t embed_dim = 512;
    size_t num_queries = 1000000;
    std::string dist = "uniform";
    double zipf_alpha = 1.1;
    std::string page_mode = "4kb";
    uint64_t seed = 42;
};

Config parse_args(int argc, char** argv) {
    Config cfg;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--vocab" && i + 1 < argc) cfg.vocab_size = std::stoull(argv[++i]);
        else if (arg == "--dim" && i + 1 < argc) cfg.embed_dim = std::stoull(argv[++i]);
        else if (arg == "--queries" && i + 1 < argc) cfg.num_queries = std::stoull(argv[++i]);
        else if (arg == "--dist" && i + 1 < argc) cfg.dist = argv[++i];
        else if (arg == "--alpha" && i + 1 < argc) cfg.zipf_alpha = std::stod(argv[++i]);
        else if (arg == "--page" && i + 1 < argc) cfg.page_mode = argv[++i];
        else if (arg == "--seed" && i + 1 < argc) cfg.seed = std::stoull(argv[++i]);
    }
    return cfg;
}

float* allocate_embedding_table(size_t total_bytes, const std::string& page_mode, size_t& mapped_bytes) {
    if (page_mode == "2mb") {
        mapped_bytes = ((total_bytes + HUGE_PAGE_SIZE - 1) / HUGE_PAGE_SIZE) * HUGE_PAGE_SIZE;
        void* hint_addr = reinterpret_cast<void*>(0x200000000000ULL);
        void* raw = mmap(hint_addr, mapped_bytes + HUGE_PAGE_SIZE,
                         PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (raw == MAP_FAILED) {
            perror("mmap failed");
            std::exit(EXIT_FAILURE);
        }

        uintptr_t raw_addr = reinterpret_cast<uintptr_t>(raw);
        uintptr_t aligned_addr = (raw_addr + HUGE_PAGE_SIZE - 1) & ~(HUGE_PAGE_SIZE - 1);

        size_t prefix = aligned_addr - raw_addr;
        if (prefix > 0) munmap(raw, prefix);
        size_t suffix = (raw_addr + mapped_bytes + HUGE_PAGE_SIZE) - (aligned_addr + mapped_bytes);
        if (suffix > 0) munmap(reinterpret_cast<void*>(aligned_addr + mapped_bytes), suffix);

        void* ptr = reinterpret_cast<void*>(aligned_addr);
        if (madvise(ptr, mapped_bytes, MADV_HUGEPAGE) != 0) {
            perror("madvise MADV_HUGEPAGE warning");
        }
        return reinterpret_cast<float*>(ptr);
    } else {
        mapped_bytes = ((total_bytes + BASE_PAGE_SIZE - 1) / BASE_PAGE_SIZE) * BASE_PAGE_SIZE;
        void* ptr = mmap(nullptr, mapped_bytes,
                         PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (ptr == MAP_FAILED) {
            perror("mmap failed");
            std::exit(EXIT_FAILURE);
        }
        madvise(ptr, mapped_bytes, MADV_NOHUGEPAGE);
        return reinterpret_cast<float*>(ptr);
    }
}

std::vector<size_t> generate_queries(const Config& cfg) {
    std::vector<size_t> indices(cfg.num_queries);
    std::mt19937_64 rng(cfg.seed);

    if (cfg.dist == "uniform") {
        std::uniform_int_distribution<size_t> dist(0, cfg.vocab_size - 1);
        for (size_t i = 0; i < cfg.num_queries; ++i) {
            indices[i] = dist(rng);
        }
    } else if (cfg.dist == "zipf") {
        std::vector<double> cdf(cfg.vocab_size);
        double sum = 0.0;
        for (size_t k = 0; k < cfg.vocab_size; ++k) {
            sum += 1.0 / std::pow(static_cast<double>(k + 1), cfg.zipf_alpha);
            cdf[k] = sum;
        }
        for (size_t k = 0; k < cfg.vocab_size; ++k) {
            cdf[k] /= sum;
        }

        std::uniform_real_distribution<double> udist(0.0, 1.0);
        for (size_t i = 0; i < cfg.num_queries; ++i) {
            double u = udist(rng);
            auto it = std::lower_bound(cdf.begin(), cdf.end(), u);
            indices[i] = static_cast<size_t>(std::distance(cdf.begin(), it));
        }
    } else {
        std::cerr << "Distribuição inválida: " << cfg.dist << "\n";
        std::exit(EXIT_FAILURE);
    }
    return indices;
}

int main(int argc, char** argv) {
    Config cfg = parse_args(argc, argv);

    size_t total_elements = cfg.vocab_size * cfg.embed_dim;
    size_t total_bytes = total_elements * sizeof(float);
    size_t mapped_bytes = 0;

    std::cout << "[Setup] V=" << cfg.vocab_size << " d=" << cfg.embed_dim
              << " (" << (total_bytes / (1024.0 * 1024.0)) << " MB)"
              << " | page=" << cfg.page_mode
              << " | dist=" << cfg.dist
              << " | queries=" << cfg.num_queries << "\n";

    float* embeddings = allocate_embedding_table(total_bytes, cfg.page_mode, mapped_bytes);

    for (size_t i = 0; i < total_elements; i += 65536) {
        embeddings[i] = static_cast<float>(i % 97) * 0.01f;
    }

    std::vector<size_t> queries = generate_queries(cfg);
    std::vector<float> accum(cfg.embed_dim, 0.0f);

#ifdef USE_GEM5
    m5_work_begin(0, 0);
#else
    if (write(3, "enable\n", 7) < 0) {}
#endif

    for (size_t q = 0; q < cfg.num_queries; ++q) {
        const float* row = embeddings + (queries[q] * cfg.embed_dim);
        for (size_t j = 0; j < cfg.embed_dim; ++j) {
            accum[j] += row[j];
        }
    }

#ifdef USE_GEM5
    m5_dump_stats(0, 0);
#else
    if (write(3, "disable\n", 8) < 0) {}
#endif

    volatile float sink = 0.0f;
    for (size_t j = 0; j < cfg.embed_dim; ++j) {
        sink += accum[j];
    }
    std::cout << "[Done] Checksum=" << sink << "\n";

    munmap(embeddings, mapped_bytes);
    return 0;
}
