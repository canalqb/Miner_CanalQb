#ifndef _ESP32_DEV_KIT_H
#define _ESP32_DEV_KIT_H

// --- Botão opcional (ex.: reinício/manual) ---
#ifndef PIN_BUTTON_1
#define PIN_BUTTON_1 0
#endif

// --- LEDs de status ---
#ifndef ACTIVE_LED
#define ACTIVE_LED HIGH
#endif

#ifndef INACTIVE_LED
#define INACTIVE_LED LOW
#endif

#ifndef LED_PIN
#define LED_PIN 2    // LED interno do ESP32
#endif

// --- Display ---
#ifndef NO_DISPLAY
#define NO_DISPLAY
#endif

// --- Hardware opcional ---
//#define HARDWARE_SHA265   // descomente se houver SHA hardware
//#define PIN_ENABLE5V 21   // pino para habilitar 5V externo (opcional)

#endif //_ESP32_DEV_KIT_H
