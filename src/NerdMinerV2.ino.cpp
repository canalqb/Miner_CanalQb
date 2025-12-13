// NerdMinerV2_minimal.ino.cpp
// Versão minimalista para ESP32 WROOM sem display ou SD
// Apenas minerador + interface web

#include <Arduino.h>
#include <WiFi.h>
#include <esp_task_wdt.h>
#include "wManager.h"       // Inicializa WiFi e web interface
#include "mining.h"         // Funções de mineração

// --- Watchdog Timer ---
#define WDT_MINER_TIMEOUT 900    // 15 minutos para miner task

// --- Inicialização do hardware ---
void initialize_hardware() {
    Serial.begin(115200);
    Serial.setTimeout(0);
    delay(10);
}

// --- Configuração do Watchdog ---
void configure_wdt() {
    esp_task_wdt_init(WDT_MINER_TIMEOUT, true); // timeout para miner
    disableCore0WDT();                           // desativa watchdog da Core 0
}

// --- Criação de tarefas RTOS ---
void create_rtos_tasks() {
    Serial.println("Iniciando tarefas RTOS...");

    TaskHandle_t minerTask1 = NULL;
    TaskHandle_t minerTask2 = NULL;

#ifdef HARDWARE_SHA265
    xTaskCreate(minerWorkerHw, "MinerHw-0", 3584, (void*)0, 3, &minerTask1);
#else
    xTaskCreate(minerWorkerSw, "MinerSw-0", 5000, (void*)0, 1, &minerTask1);
#endif
    if (minerTask1) esp_task_wdt_add(minerTask1);

#if (CONFIG_ESP32_APPTRACE_ENABLE != 0) && (SOC_CPU_CORES_NUM >= 2)
    xTaskCreate(minerWorkerSw, "MinerSw-1", 5000, (void*)1, 1, &minerTask2);
    if (minerTask2) esp_task_wdt_add(minerTask2);
#endif

    vTaskPrioritySet(NULL, 4);
}

// --- Setup principal ---
void setup() {
    Serial.println("NerdMiner v2 minimal iniciando...");

    initialize_hardware();
    configure_wdt();

    // Inicializa WiFi e web interface
    init_WifiManager();

    // Criação de tarefas de mineração
    create_rtos_tasks();

    Serial.println("Setup completo. Loop principal iniciado.");
}

// --- Loop principal ---
void loop() {
    wifiManagerProcess(); // processa WiFi sem bloquear
    vTaskDelay(50 / portTICK_PERIOD_MS); // pequena pausa para liberar Core 0
}
