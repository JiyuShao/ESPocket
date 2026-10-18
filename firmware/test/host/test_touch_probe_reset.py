"""The actual Board Manager initializer must release touch reset before probing."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
COMPONENT = 'espressif__esp_board_manager'
REL = 'devices/dev_lcd_touch/dev_lcd_touch_sub_i2c.c'


def exercise(source):
    text = (Path(source) / REL).read_text()
    text = text[text.index('static const char *TAG'):text.index('int dev_lcd_touch_sub_i2c_deinit(')]
    harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#define ESP_LOGE(...)
#define ESP_LOGW(...)
#define ESP_LOGI(...)
#define ESP_OK 0
#define ESP_IDF_VERSION_VAL(a,b,c) ((a)*10000+(b)*100+(c))
#define ESP_IDF_VERSION 60001
#define GPIO_NUM_NC -1
#define GPIO_MODE_OUTPUT 1
#define BIT64(n) (UINT64_C(1) << (n))
#define pdMS_TO_TICKS(n) (n)
typedef int esp_err_t;
typedef void *i2c_master_bus_handle_t;
typedef void *esp_lcd_panel_io_handle_t;
typedef void *esp_lcd_touch_handle_t;
typedef struct { int dev_addr; } esp_lcd_panel_io_i2c_config_t;
typedef struct { int rst_gpio_num; struct { int reset; } levels; } esp_lcd_touch_config_t;
typedef struct { uint64_t pin_bit_mask; int mode; } gpio_config_t;
typedef struct {
    const char *name;
    struct { struct { const char *i2c_name; int i2c_addr_count; uint16_t i2c_addr[2]; esp_lcd_panel_io_i2c_config_t io_i2c_config; } i2c; } sub_cfg;
    esp_lcd_touch_config_t touch_config;
} dev_lcd_touch_config_t;
typedef struct { void *io_handle, *touch_handle; } dev_lcd_touch_handles_t;
static bool awake, asserted, configured;
static int active, reset_count, ref_count, release_count, probes, factory_calls, fault;
int gpio_config(const gpio_config_t *c) { assert(c->pin_bit_mask == BIT64(2)); if (fault == 1) return -1; configured = true; return 0; }
int gpio_set_level(int pin, int level) {
    assert(pin == 2 && configured);
    if (fault == 2) return -1;
    if (level == active) asserted = true;
    else if (asserted) { awake = true; ++reset_count; }
    return 0;
}
int gpio_reset_pin(int pin) { assert(pin == 2); ++release_count; configured = false; return 0; }
void vTaskDelay(int ticks) { assert(ticks >= 10); }
int esp_board_periph_ref_handle(const char *n, void **h) { *h = (void *)1; ++ref_count; return 0; }
void esp_board_periph_unref_handle(const char *n) { --ref_count; }
int i2c_master_probe(void *b, int addr, int timeout) {
    ++probes; assert(addr == 0x5a);
    return awake && fault != 3 ? 0 : -1;
}
int periph_i2c_set_effective_addr_internal(const char *b, const char *n, int a) { return 0; }
void periph_i2c_clear_effective_addr_internal(const char *n) {}
int esp_lcd_new_panel_io_i2c(void *b, const esp_lcd_panel_io_i2c_config_t *c, void **h) { *h = (void *)2; return 0; }
void esp_lcd_panel_io_del(void *h) {}
void esp_lcd_touch_del(void *h) {}
const char *esp_err_to_name(int e) { return "injected"; }
esp_err_t lcd_touch_factory_entry_t(const esp_lcd_panel_io_handle_t io, const esp_lcd_touch_config_t *cfg, esp_lcd_touch_handle_t *h) {
    ++factory_calls; assert(awake); if (fault == 4) return -1; *h = (void *)3; return 0;
}
'''
    harness += text + r'''
int main() {
    dev_lcd_touch_config_t c = {.name="touch", .sub_cfg.i2c={.i2c_name="bus",.i2c_addr_count=1,.i2c_addr={0xb4}},.touch_config.rst_gpio_num=2};
    for (active=0; active<=1; ++active) {
        awake=asserted=configured=false; reset_count=probes=factory_calls=0; c.touch_config.levels.reset=active;
        void *h=NULL;
        assert(dev_lcd_touch_sub_i2c_init(&c,sizeof(c),&h)==0 && "touch must reset before I2C probe");
        assert(h && reset_count==1 && probes==1 && factory_calls==1 && ref_count==1);
        free(h); ref_count=0;
    }
    active=0; c.touch_config.levels.reset=0;
    for (fault=1; fault<=4; ++fault) {
        awake=asserted=configured=false; release_count=0; void *h=NULL;
        assert(dev_lcd_touch_sub_i2c_init(&c,sizeof(c),&h)==-1);
        assert(!h && ref_count==0 && !configured);
        assert(release_count==(fault==1 ? 0 : 1));
    }
    fault=0; c.touch_config.rst_gpio_num=GPIO_NUM_NC; awake=true; configured=false;
    void *h=NULL; assert(dev_lcd_touch_sub_i2c_init(&c,sizeof(c),&h)==0); free(h);
}
'''
    with tempfile.TemporaryDirectory(prefix='espocket-touch-probe-') as directory:
        p=Path(directory);(p/'test.c').write_text(harness)
        subprocess.run(['clang','-std=c11',str(p/'test.c'),'-o',str(p/'test')],check=True)
        subprocess.run([str(p/'test')],check=True,capture_output=True,text=True)


class TouchProbeResetTest(unittest.TestCase):
    def test_original_probes_before_touch_can_reset(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            exercise(ROOT/'firmware/managed_components'/COMPONENT)
        self.assertIn('touch must reset before I2C probe',failure.exception.stderr)

    def test_owner_resets_before_probe_and_cleans_failures(self):
        sys.path.insert(0,str(ROOT/'scripts/firmware'))
        from prepare_patched_component import prepare
        with tempfile.TemporaryDirectory(prefix='espocket-touch-owner-') as directory:
            source=prepare(ROOT/'firmware/managed_components'/COMPONENT,
                           ROOT/'firmware/patches'/COMPONENT/'0.5.15/manifest.json',Path(directory)/'board')
            exercise(source)
