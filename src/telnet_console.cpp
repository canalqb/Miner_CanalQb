#include <WiFi.h>
#include "telnet_console.h"

WiFiServer telnetServer(23);
WiFiClient telnetClient;

void telnetConsoleSetup() {
    telnetServer.begin();
}

void telnetConsoleLoop() {
    if (telnetServer.hasClient()) {
        telnetClient = telnetServer.available();
        telnetClient.println("ESP32 console conectado");
    }

    if (telnetClient && telnetClient.connected() && telnetClient.available()) {
        String cmd = telnetClient.readStringUntil('\n');
        cmd.trim();

        if (cmd == "status") {
            telnetClient.println("Miner ativo");
        } else if (cmd == "reboot") {
            telnetClient.println("Reiniciando...");
            ESP.restart();
        } else {
            telnetClient.println("Comando desconhecido");
        }
    }
}
