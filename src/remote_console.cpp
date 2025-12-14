// remote_console.cpp
#include <Arduino.h>
#include <WiFi.h>
#include "remote_console.h"
#include "ota_manager.h"
#include "settings.h"

// --------------------------------------------------
// Configurações
// --------------------------------------------------
#define CONSOLE_PORT        2222
#define CONSOLE_PASSWORD    "canalqb"     // 🔒 MUDE EM PRODUÇÃO!
#define CONSOLE_TIMEOUT_MS  300000        // 5 minutos

// Estatísticas globais (definidas em mining.cpp)
extern uint32_t g_hashes;
extern uint32_t g_Mhashes;
extern volatile uint32_t g_shares;
extern volatile uint32_t g_valids;
extern double g_best_diff;
extern uint64_t g_upTime;
extern TSettings Settings;

static WiFiServer consoleServer(CONSOLE_PORT);
static WiFiClient consoleClient;
static bool authenticated = false;
static unsigned long lastActivity = 0;

// --------------------------------------------------
// Utilitários internos
// --------------------------------------------------
static void sendPrompt() {
    if (consoleClient && consoleClient.connected()) {
        consoleClient.print("> ");
        consoleClient.flush();
    }
}

static void closeClient() {
    authenticated = false;
    if (consoleClient && consoleClient.connected()) {
        consoleClient.stop();
    }
}

static bool isTimeout(unsigned long last, unsigned long timeout) {
    return (millis() - last) > timeout;
}

// --------------------------------------------------
// API pública
// --------------------------------------------------

void remoteConsoleSetup() {
    consoleServer.begin();
    consoleServer.setNoDelay(true);
    Serial.printf("[REMOTE CONSOLE] Ouvindo na porta %d\n", CONSOLE_PORT);
}

void remoteConsoleLoop() {
    // Aceitar novo cliente (somente um por vez)
    if (consoleServer.hasClient()) {
        WiFiClient newClient = consoleServer.available();
        if (consoleClient && consoleClient.connected()) {
            newClient.println("ERROR: Console already in use");
            newClient.stop();
        } else {
            consoleClient = newClient;
            authenticated = false;
            lastActivity = millis();
            consoleClient.println("\nNerdMiner v2 Remote Console");
            consoleClient.println("Enter password:");
            consoleClient.flush();
        }
    }

    // Verificar timeout
    if (consoleClient && consoleClient.connected() && isTimeout(lastActivity, CONSOLE_TIMEOUT_MS)) {
        consoleClient.println("\nSession timeout.");
        consoleClient.flush();
        closeClient();
        return;
    }

    // Sair se cliente inválido
    if (!consoleClient || !consoleClient.connected()) {
        return;
    }

    // Ler comando
    if (!consoleClient.available()) return;

    char buffer[128]; // aumentado para acomodar endereços longos
    size_t len = consoleClient.readBytesUntil('\n', buffer, sizeof(buffer) - 1);
    if (len == 0) return;

    buffer[len] = '\0';
    while (len > 0 && (buffer[len - 1] == '\r' || buffer[len - 1] == '\n')) {
        buffer[--len] = '\0';
    }

    lastActivity = millis();

    // Autenticação
    if (!authenticated) {
        if (strcmp(buffer, CONSOLE_PASSWORD) == 0) {
            authenticated = true;
            consoleClient.println("OK");
            consoleClient.println("Type 'help' for commands.");
            sendPrompt();
        } else {
            consoleClient.println("ERROR: Invalid password");
            consoleClient.flush();
            closeClient();
        }
        return;
    }

    // Comandos
    if (strcmp(buffer, "help") == 0) {
        consoleClient.println("Commands:");
        consoleClient.println("  help    - Show this help");
        consoleClient.println("  status  - WiFi and OTA status");
        consoleClient.println("  stats   - Mining statistics");
        consoleClient.println("  ota     - Start OTA server");
        consoleClient.println("  reboot  - Restart device");
        consoleClient.println("  set wallet <address> - Update BTC wallet");
        consoleClient.println("  quit    - Close session");
    }
    else if (strcmp(buffer, "status") == 0) {
        consoleClient.printf("WiFi: %s\n", WiFi.status() == WL_CONNECTED ? "Connected" : "Disconnected");
        if (WiFi.status() == WL_CONNECTED) {
            consoleClient.printf("IP: %s\n", WiFi.localIP().toString().c_str());
        }
        consoleClient.printf("OTA active: %s\n", otaIsActive() ? "Yes" : "No");
    }
    else if (strcmp(buffer, "stats") == 0) {
        uint64_t total_hashes = (uint64_t)g_Mhashes * 1000000ULL + (uint64_t)g_hashes;
        float khs = g_upTime ? (total_hashes / 1000.0f) / g_upTime : 0.0f;
        consoleClient.printf("Uptime: %llus\n", g_upTime);
        consoleClient.printf("Hashes: %llu\n", total_hashes);
        consoleClient.printf("Avg Hashrate: %.2f KH/s\n", khs);
        consoleClient.printf("Shares: %lu\n", (unsigned long)g_shares);
        consoleClient.printf("Valid: %lu\n", (unsigned long)g_valids);
        consoleClient.printf("Best Diff: %.6f\n", g_best_diff);
    }
    else if (strcmp(buffer, "ota") == 0) {
        if (!otaIsActive()) otaStart();
        consoleClient.printf("OTA: http://%s/\n", WiFi.localIP().toString().c_str());
    }
    else if (strcmp(buffer, "reboot") == 0) {
        consoleClient.println("Rebooting...");
        consoleClient.flush();
        delay(500);
        ESP.restart();
    }
    else if (strncmp(buffer, "set wallet ", 11) == 0) {
        if (strlen(buffer) > 11) {
            Settings.BtcWallet = String(buffer + 11);
            consoleClient.println("Wallet updated");
        } else {
            consoleClient.println("ERROR: Missing wallet address");
        }
    }
    else if (strcmp(buffer, "quit") == 0 || strcmp(buffer, "exit") == 0) {
        consoleClient.println("Bye!");
        consoleClient.flush();
        closeClient();
    }
    else {
        consoleClient.println("ERROR: Unknown command. Type 'help'.");
    }

    sendPrompt();
}

void remoteConsoleStop() {
    if (consoleClient && consoleClient.connected()) {
        consoleClient.println("Console stopped by system.");
        consoleClient.flush();
        delay(100);
    }
    closeClient();
}

bool remoteConsoleIsConnected() {
    return (consoleClient && consoleClient.connected() && authenticated);
}