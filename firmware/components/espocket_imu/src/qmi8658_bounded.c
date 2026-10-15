// SPDX-License-Identifier: Apache-2.0
// Keep the audited vendor bytes intact while bounding shared-bus transactions.
// The original driver requests a one-second timeout for every register access.
#include "driver/i2c_master.h"
static const int transaction_timeout_ms = 20;
static esp_err_t bounded_transmit(i2c_master_dev_handle_t device, const uint8_t *data, size_t size, int vendor_timeout)
{
    (void)vendor_timeout;
    return i2c_master_transmit(device, data, size, transaction_timeout_ms);
}
static esp_err_t bounded_receive(i2c_master_dev_handle_t device, const uint8_t *write, size_t write_size,
                                uint8_t *read, size_t read_size, int vendor_timeout)
{
    (void)vendor_timeout;
    return i2c_master_transmit_receive(device, write, write_size, read, read_size, transaction_timeout_ms);
}
#define i2c_master_transmit bounded_transmit
#define i2c_master_transmit_receive bounded_receive
#include "../upstream/qmi8658.c"
#undef i2c_master_transmit
#undef i2c_master_transmit_receive
