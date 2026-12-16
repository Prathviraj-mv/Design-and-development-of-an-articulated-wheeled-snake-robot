#include "wokwi-api.h"
#include <stdlib.h>

typedef struct { pin_t out; uint32_t force; } state_t;

static void update(void *data) {
  state_t *s = (state_t *)data;
  float force = attr_read(s->force);
  if (force > 100) force = 100;
  // Wokwi virtual ADC reference is 5 V; this is a signal model, not a physical divider.
  pin_dac_write(s->out, force * 0.05f);
}

void chip_init(void) {
  state_t *s = calloc(1, sizeof(state_t));
  s->out = pin_init("OUT", ANALOG);
  s->force = attr_init("force", 0);
  const timer_config_t config = { .callback = update, .user_data = s };
  timer_t timer = timer_init(&config);
  update(s);
  timer_start(timer, 20000, true);
}
