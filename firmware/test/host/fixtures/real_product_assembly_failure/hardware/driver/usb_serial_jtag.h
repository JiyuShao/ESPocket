#pragma once
#include <cstddef>
#include "esp_err.h"
#include "freertos/FreeRTOS.h"
struct usb_serial_jtag_driver_config_t { size_t tx_buffer_size,rx_buffer_size; };
bool usb_serial_jtag_is_driver_installed();
inline bool usb_serial_jtag_is_connected(){return false;}
esp_err_t usb_serial_jtag_driver_install(const usb_serial_jtag_driver_config_t *);
esp_err_t usb_serial_jtag_driver_uninstall();
int usb_serial_jtag_read_bytes(void*,size_t,TickType_t);
int usb_serial_jtag_write_bytes(const void*,size_t,TickType_t);
