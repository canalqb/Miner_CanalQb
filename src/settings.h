// settings.h
#ifndef SETTINGS_H
#define SETTINGS_H

#include <Arduino.h>

struct TSettings {
    String PoolAddress = "solo.ckpool.org";
    uint16_t PoolPort = 3333;
    String BtcWallet = "1Hd7gVQ3mJs5D9w3gKvR8F5M7eYbC2pQrA";
    String PoolPassword = "x";
    bool saveStats = true;
    // REMOVA: int Timezone;
};

extern TSettings Settings;

#endif