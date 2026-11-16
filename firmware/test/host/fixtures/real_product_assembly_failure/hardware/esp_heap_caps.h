#pragma once
#include <cstdlib>
#include <cstdint>
constexpr unsigned MALLOC_CAP_8BIT=1, MALLOC_CAP_SPIRAM=2, MALLOC_CAP_INTERNAL=4, MALLOC_CAP_DMA=8;
inline void *heap_caps_malloc(size_t size,unsigned) { return std::malloc(size); }
inline void *heap_caps_calloc(size_t count,size_t size,unsigned) { return std::calloc(count,size); }
inline void *heap_caps_realloc(void *pointer,size_t size,unsigned) { return std::realloc(pointer,size); }
inline void heap_caps_free(void *pointer) { std::free(pointer); }
inline size_t heap_caps_get_free_size(unsigned) { return 64*1024*1024; }
inline size_t heap_caps_get_largest_free_block(unsigned) { return 64*1024*1024; }
