"""Resource failure signals shared by offline logs and device test admission.

Absence of a known failure is not evidence that a memory/storage budget passed.
"""
import re

ANSI_ESCAPE = re.compile(rb'\x1b\[[0-?]*[ -/]*[@-~]')
STARTUP_MARKER = b'ESPocket started'
PROTOCOL_PREFIXES = (b'@ESPTEST ', b'TX @ESPTEST ', b'RX @ESPTEST ')

PATTERNS = (
    ('memory_allocation', re.compile(
        rb'\bESP_ERR_NO_MEM\b|\bmalloc buffer fail\b|\b(?:malloc|calloc|realloc) failed\b|'
        rb'\b(?:failed to allocate|allocation failed|out of memory|std::bad_alloc)\b|'
        rb'\ballocate\b[^\r\n]{0,80}\b(?:memory|buffers?|descriptors?)\b[^\r\n]{0,80}\bfailed\b', re.I)),
    ('filesystem_capacity', re.compile(
        rb'\b(?:ENOSPC|LFS_ERR_NOSPC)\b|\bNo space left on device\b', re.I)),
    ('nvs_capacity', re.compile(rb'\bESP_ERR_NVS_(?:NOT_ENOUGH_SPACE|NO_FREE_PAGES)\b', re.I)),
    ('heap_integrity', re.compile(rb'\bCORRUPT HEAP\b|\bBad (?:head|tail) at\b', re.I)),
    ('stack_overflow', re.compile(
        rb'\bA stack overflow in task\b|\bStack canary watchpoint triggered\b', re.I)),
)
RX_BUFFERS = re.compile(rb'Expected to init (\d+) rx buffer, actual is (\d+)', re.I)


def resource_failure(line):
    clean = ANSI_ESCAPE.sub(b'', line)
    # Protocol payloads may contain user content; only classify ordinary logs.
    if clean.lstrip().startswith(PROTOCOL_PREFIXES):
        return None
    for category, pattern in PATTERNS:
        if pattern.search(clean):
            return category
    match = RX_BUFFERS.search(clean)
    if match and int(match[1]) != int(match[2]):
        return 'driver_buffer_shortfall'
    return None


def resource_failures(data):
    # Keep raw logs private; reports carry only line numbers and categories.
    return [{'line': number, 'category': category}
            for number, line in enumerate(data.splitlines(), 1)
            if (category := resource_failure(line))]


def startup_verdict(data):
    """A later startup marker cannot erase an earlier allocation failure."""
    failures = resource_failures(data)
    if failures:
        first = failures[0]
        return 1, f"FAIL: resource {first['category']} at log line {first['line']}"
    clean = b'\n'.join(line for line in ANSI_ESCAPE.sub(b'', data).splitlines()
                       if not line.lstrip().startswith(PROTOCOL_PREFIXES))
    if any(marker in clean for marker in (b'Guru Meditation', b'panic_abort',
                                         b'assert failed:', b'abort() was called')):
        return 1, 'FAIL: device panic observed during startup'
    if STARTUP_MARKER in clean:
        return 0, 'PASS: startup marker observed without known resource failures; resource budgets not measured'
    return 2, 'INCONCLUSIVE: startup completion marker was not observed'
