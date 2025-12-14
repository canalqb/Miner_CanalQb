#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Update.h>
#include "ota_manager.h"

// --------------------------------------------------
// Configurações OTA
// --------------------------------------------------
#define OTA_PORT       80
#define OTA_USER       "admin"
#define OTA_PASS       "admin123"   // <<< MUDE ISSO EM PRODUÇÃO!

static WebServer otaServer(OTA_PORT);
static bool otaActive = false;
static bool shouldRestart = false;

// --------------------------------------------------
// Página HTML simples
// --------------------------------------------------
static const char OTA_PAGE[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>NerdMiner OTA</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 40px; }
    h2 { color: #2c3e50; }
    input[type="submit"] { padding: 8px 16px; background: #3498db; color: white; border: none; border-radius: 4px; cursor: pointer; }
    input[type="submit"]:hover { background: #2980b9; }
  </style>
</head>
<body>
  <h2>Atualização de Firmware (OTA)</h2>
  <form method="POST" action="/update" enctype="multipart/form-data">
    <input type="file" name="update" accept=".bin,.factory" required>
    <input type="submit" value="Enviar e Atualizar">
  </form>
</body>
</html>
)rawliteral";

// --------------------------------------------------
// Função auxiliar para reiniciar com segurança
// --------------------------------------------------
void scheduleRestart() {
    shouldRestart = true;
}

// --------------------------------------------------
// Setup OTA (rotas)
// --------------------------------------------------
void otaSetup() {
    otaServer.on("/", HTTP_GET, []() {
        if (!otaServer.authenticate(OTA_USER, OTA_PASS)) {
            return otaServer.requestAuthentication();
        }
        otaServer.send_P(200, "text/html", OTA_PAGE);
    });

    otaServer.on("/update", HTTP_POST,
        // Handler de resposta (após upload)
        []() {
            if (!otaServer.authenticate(OTA_USER, OTA_PASS)) {
                return otaServer.requestAuthentication();
            }

            otaServer.sendHeader("Connection", "close");
            otaServer.sendHeader("Access-Control-Allow-Origin", "*");
            if (Update.hasError()) {
                otaServer.send(200, "text/plain", "FAIL\n" + String(Update.errorString()));
            } else {
                otaServer.send(200, "text/plain", "OK\nReiniciando...");
                scheduleRestart(); // Marca para reiniciar no loop
            }
        },
        // Handler de upload (durante o envio)
        []() {
            HTTPUpload& upload = otaServer.upload();

            if (upload.status == UPLOAD_FILE_START) {
                Serial.printf("OTA: Iniciando atualização: %s\n", upload.filename.c_str());

                // Opcional: verificar extensão
                if (!upload.filename.endsWith(".bin") && !upload.filename.endsWith(".factory")) {
                    Serial.println("OTA: Arquivo não é .bin ou .factory — ignorando");
                    Update.abort();
                    return;
                }

                if (!Update.begin(UPDATE_SIZE_UNKNOWN, U_FLASH)) {
                    Update.printError(Serial);
                }
            }
            else if (upload.status == UPLOAD_FILE_WRITE) {
                if (Update.write(upload.buf, upload.currentSize) != upload.currentSize) {
                    Update.printError(Serial);
                }
            }
            else if (upload.status == UPLOAD_FILE_END) {
                if (Update.end(true)) {
                    Serial.printf("OTA: Sucesso! (%u bytes)\n", upload.totalSize);
                } else {
                    Update.printError(Serial);
                }
            }
        }
    );
}

// --------------------------------------------------
// Ativa OTA sob demanda
// --------------------------------------------------
void otaStart() {
    if (otaActive) return;

    otaServer.begin();
    otaActive = true;
    shouldRestart = false;

    Serial.println("[OTA] Servidor ativado");
    Serial.printf("[OTA] Acesse: http://%s/\n", WiFi.localIP().toString().c_str());
}

// --------------------------------------------------
// Loop OTA (chamado periodicamente)
// --------------------------------------------------
void otaHandle() {
    if (otaActive) {
        otaServer.handleClient();
        // Não use delay() aqui — o handleClient() já é não-bloqueante
    }

    // Reinicia apenas após garantir que a resposta foi enviada
    if (shouldRestart) {
        // Pequeno delay para garantir que a resposta chegue
        delay(1000);
        ESP.restart();
    }
}

// --------------------------------------------------
// Status
// --------------------------------------------------
bool otaIsActive() {
    return otaActive;
}