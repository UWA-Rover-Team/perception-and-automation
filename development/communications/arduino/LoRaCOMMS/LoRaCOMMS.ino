#include <ArduinoJson.h>
#include "serial_com.h"

// void* comloop;

scom test;

// Turns the 'PRG' button into the power button, long press is off 
#define HELTEC_POWER_BUTTON   // must be before "#include <heltec_unofficial.h>"
#include <heltec_unofficial.h>

// Pause between transmited packets in seconds.
// Set to zero to only transmit a packet when pressing the user button
// Will not exceed 1% duty cycle, even if you set a lower value.
#define PAUSE               300

// Frequency in MHz. Keep the decimal point to designate float.
// Check your own rules and regulations to see what is legal where you are.
#define FREQUENCY           866.3       // for Europe
// #define FREQUENCY           905.2       // for US

// LoRa bandwidth. Keep the decimal point to designate float.
// Allowed values are 7.8, 10.4, 15.6, 20.8, 31.25, 41.7, 62.5, 125.0, 250.0 and 500.0 kHz.
#define BANDWIDTH           250.0

// Number from 5 to 12. Higher means slower but higher "processor gain",
// meaning (in nutshell) longer range and more robust against interference. 
#define SPREADING_FACTOR    9

// Transmit power in dBm. 0 dBm = 1 mW, enough for tabletop-testing. This value can be
// set anywhere between -9 dBm (0.125 mW) to 22 dBm (158 mW). Note that the maximum ERP
// (which is what your antenna maximally radiates) on the EU ISM band is 25 mW, and that
// transmissting without an antenna can damage your hardware.
#define TRANSMIT_POWER      0

String rxdata;
volatile bool rxFlag = false;
long counter = 0;
uint64_t last_tx = 0;
uint64_t tx_time;
uint64_t minimum_pause;

bool doesloop=false;
void setup() {
  // Initialize Serial port
  Serial.begin(9600);
  while (!Serial)
    continue;
  
  // test=new scom("test","test");
  // // Allocate the JSON document
  // JsonDocument doc;

  // // Add values in the document
  // doc["sensor"] = "gps";
  // doc["time"] = 1351824120;

  // // Add an array.
  // JsonArray data = doc["data"].to<JsonArray>();
  // data.add(48.756080);
  // data.add(2.302038);

  // // Generate the minified JSON and send it to the Serial port.
  // serializeJson(doc, Serial);
  // The above line prints:
  // {"sensor":"gps","time":1351824120,"data":[48.756080,2.302038]}

  // Start a new line
  // Serial.println();

  // // Generate the prettified JSON and send it to the Serial port.
  // serializeJsonPretty(doc, Serial);
  // The above line prints:
  // {
  //   "sensor": "gps",
  //   "time": 1351824120,
  //   "data": [
  //     48.756080,
  //     2.302038
  //   ]
  // }
  Serial.println("start");
  // comloop=*initloop;

  heltec_setup();
  // both.println("Radio init");
  RADIOLIB_OR_HALT(radio.begin());
  // Set the callback function for received packets
  radio.setDio1Action(rx);
  // Set radio parameters
  // both.printf("Frequency: %.2f MHz\n", FREQUENCY);
  RADIOLIB_OR_HALT(radio.setFrequency(FREQUENCY));
  // both.printf("Bandwidth: %.1f kHz\n", BANDWIDTH);
  RADIOLIB_OR_HALT(radio.setBandwidth(BANDWIDTH));
  // both.printf("Spreading Factor: %i\n", SPREADING_FACTOR);
  RADIOLIB_OR_HALT(radio.setSpreadingFactor(SPREADING_FACTOR));
  // both.printf("TX power: %i dBm\n", TRANSMIT_POWER);
  RADIOLIB_OR_HALT(radio.setOutputPower(TRANSMIT_POWER));
  // Start receiving
  RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
  
}


void loop(){
  // if (doesloop){
  //   talkloop();
  //   sendloop();
  // // }else{
  // //   initloop();
  // // }
  // JsonDocument doc;

  // // Add values in the document
  // doc["sensor"] = "gps";
  // doc["time"] = 1351824120;

  // // Add an array.
  // JsonArray data = doc["data"].to<JsonArray>();
  // data.add(48.756080);
  // data.add(2.302038);
  // delay(1000);
  // test.setdoc(doc);
  // test.setpair("String key", "String value");
  test.comLoop();
  // test.send("test","test");
  heltec_loop();
   bool tx_legal = millis() > last_tx + minimum_pause;
  if (Serial.available() > 0&&test.doesloop) {
//     // read the incoming byte:
    String name = Serial.readStringUntil('\n');
    // Serial.printn
    // Serial.print("sending ");
    // Serial.print(name);
    // Serial.println();
      if (!tx_legal) {
        // both.printf("Legal limit, wait %i sec.\n", (int)((minimum_pause - (millis() - last_tx)) / 1000) + 1);
        return;
      }
    radio.clearDio1Action();
    heltec_led(50); // 50% brightness is plenty for this LED
    tx_time = millis();
    RADIOLIB(radio.transmit(name.c_str()));
    tx_time = millis() - tx_time;
    heltec_led(0);
    // if (_radiolib_status == RADIOLIB_ERR_NONE) {
    //   both.printf("OK (%i ms)\n", (int)tx_time);
    // } else {
    //   both.printf("fail (%i)\n", _radiolib_status);
    // }
    // Maximum 1% duty cycle
    minimum_pause = tx_time * 100;
    last_tx = millis();
    radio.setDio1Action(rx);
    RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
  }
  
 
  // Transmit a packet every PAUSE seconds or when the button is pressed
  // if ((PAUSE && tx_legal && millis() - last_tx > (PAUSE * 1000)) || button.isSingleClick()) {
  //   // In case of button click, tell user to wait
  //   if (!tx_legal) {
  //     // both.printf("Legal limit, wait %i sec.\n", (int)((minimum_pause - (millis() - last_tx)) / 1000) + 1);
  //     return;
  //   }
  //   // both.printf("TX [%s] ", String(counter).c_str());
  //   radio.clearDio1Action();
  //   heltec_led(50); // 50% brightness is plenty for this LED
  //   tx_time = millis();
  //   RADIOLIB(radio.transmit(String(counter++).c_str()));
  //   tx_time = millis() - tx_time;
  //   heltec_led(0);
  //   // if (_radiolib_status == RADIOLIB_ERR_NONE) {
  //   //   both.printf("OK (%i ms)\n", (int)tx_time);
  //   // } else {
  //   //   both.printf("fail (%i)\n", _radiolib_status);
  //   // }
  //   // Maximum 1% duty cycle
  //   minimum_pause = tx_time * 100;
  //   last_tx = millis();
  //   radio.setDio1Action(rx);
  //   RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
  // }
 
  // If a packet was received, display it and the RSSI and SNR
  if (rxFlag) {
    rxFlag = false;
    radio.readData(rxdata);
    if (_radiolib_status == RADIOLIB_ERR_NONE) {
      // both.printf("RX [%s]\n", rxdata.c_str());
      // both.printf("  RSSI: %.2f dBm\n", radio.getRSSI());
      // both.printf("  SNR: %.2f dB\n", radio.getSNR());
      test.setpair("rx", rxdata.c_str());
      test.setpair("RSSi", String(radio.getRSSI(),2));
      test.setpair("SNR", String(radio.getSNR(),2));
      test.send("test","test");
    }
    RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
  }
  
}


  


// void sendloop(){
//   if (Serial.available() > 0) {
//     // read the incoming byte:
//     String name = Serial.readStringUntil('\n');

//     // // say what you got:
//     Serial.print("sending ");
//     Serial.print(name);
//     Serial.println();
//   }
// }

// void talkloop() {
  
//   // Allocate the JSON document
//   JsonDocument doc;

//   // Add values in the document
//   doc["sensor"] = "gps";
//   doc["time"] = 1351824120;

//   // Add an array.
//   JsonArray data = doc["data"].to<JsonArray>();
//   data.add(48.756080);
//   data.add(2.302038);

//   // Generate the minified JSON and send it to the Serial port.
//   serializeJson(doc, Serial);
//   Serial.println();
//   // not used in this example
//   delay(1000);

//   // Generate the prettified JSON and send it to the Serial port.
//   // serializeJsonPretty(doc, Serial);
// }

// void initloop(){
//   Serial.println("start");
 
//   // send data only when you receive data:
//   if (Serial.available() > 0) {
//     // read the incoming byte:
//     String name = Serial.readStringUntil('\n');
//     if(name=="GO"){
//       doesloop=true;
//     }

//     // // say what you got:
//     // Serial.print("Hello, ");
//     // Serial.print(name);
//     // Serial.println("!");
//   }
//   delay(1000);
// }


/**
 * Send and receive LoRa-modulation packets with a sequence number, showing RSSI
 * and SNR for received packets on the little display.
 *
 * Note that while this send and received using LoRa modulation, it does not do
 * LoRaWAN. For that, see the LoRaWAN_TTN example.
 *
 * This works on the stick, but the output on the screen gets cut off.
*/



// // Turns the 'PRG' button into the power button, long press is off 
// #define HELTEC_POWER_BUTTON   // must be before "#include <heltec_unofficial.h>"
// #include <heltec_unofficial.h>

// // Pause between transmited packets in seconds.
// // Set to zero to only transmit a packet when pressing the user button
// // Will not exceed 1% duty cycle, even if you set a lower value.
// #define PAUSE               300

// // Frequency in MHz. Keep the decimal point to designate float.
// // Check your own rules and regulations to see what is legal where you are.
// #define FREQUENCY           866.3       // for Europe
// // #define FREQUENCY           905.2       // for US

// // LoRa bandwidth. Keep the decimal point to designate float.
// // Allowed values are 7.8, 10.4, 15.6, 20.8, 31.25, 41.7, 62.5, 125.0, 250.0 and 500.0 kHz.
// #define BANDWIDTH           250.0

// // Number from 5 to 12. Higher means slower but higher "processor gain",
// // meaning (in nutshell) longer range and more robust against interference. 
// #define SPREADING_FACTOR    9

// // Transmit power in dBm. 0 dBm = 1 mW, enough for tabletop-testing. This value can be
// // set anywhere between -9 dBm (0.125 mW) to 22 dBm (158 mW). Note that the maximum ERP
// // (which is what your antenna maximally radiates) on the EU ISM band is 25 mW, and that
// // transmissting without an antenna can damage your hardware.
// #define TRANSMIT_POWER      0

// String rxdata;
// volatile bool rxFlag = false;
// long counter = 0;
// uint64_t last_tx = 0;
// uint64_t tx_time;
// uint64_t minimum_pause;

// void setup() {
//   heltec_setup();
//   both.println("Radio init");
//   RADIOLIB_OR_HALT(radio.begin());
//   // Set the callback function for received packets
//   radio.setDio1Action(rx);
//   // Set radio parameters
//   both.printf("Frequency: %.2f MHz\n", FREQUENCY);
//   RADIOLIB_OR_HALT(radio.setFrequency(FREQUENCY));
//   both.printf("Bandwidth: %.1f kHz\n", BANDWIDTH);
//   RADIOLIB_OR_HALT(radio.setBandwidth(BANDWIDTH));
//   both.printf("Spreading Factor: %i\n", SPREADING_FACTOR);
//   RADIOLIB_OR_HALT(radio.setSpreadingFactor(SPREADING_FACTOR));
//   both.printf("TX power: %i dBm\n", TRANSMIT_POWER);
//   RADIOLIB_OR_HALT(radio.setOutputPower(TRANSMIT_POWER));
//   // Start receiving
//   RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
// }

// void loop() {
//   heltec_loop();
  
//   bool tx_legal = millis() > last_tx + minimum_pause;
//   // Transmit a packet every PAUSE seconds or when the button is pressed
//   if ((PAUSE && tx_legal && millis() - last_tx > (PAUSE * 1000)) || button.isSingleClick()) {
//     // In case of button click, tell user to wait
//     if (!tx_legal) {
//       both.printf("Legal limit, wait %i sec.\n", (int)((minimum_pause - (millis() - last_tx)) / 1000) + 1);
//       return;
//     }
//     both.printf("TX [%s] ", String(counter).c_str());
//     radio.clearDio1Action();
//     heltec_led(50); // 50% brightness is plenty for this LED
//     tx_time = millis();
//     RADIOLIB(radio.transmit(String(counter++).c_str()));
//     tx_time = millis() - tx_time;
//     heltec_led(0);
//     if (_radiolib_status == RADIOLIB_ERR_NONE) {
//       both.printf("OK (%i ms)\n", (int)tx_time);
//     } else {
//       both.printf("fail (%i)\n", _radiolib_status);
//     }
//     // Maximum 1% duty cycle
//     minimum_pause = tx_time * 100;
//     last_tx = millis();
//     radio.setDio1Action(rx);
//     RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
//   }

//   // If a packet was received, display it and the RSSI and SNR
//   if (rxFlag) {
//     rxFlag = false;
//     radio.readData(rxdata);
//     if (_radiolib_status == RADIOLIB_ERR_NONE) {
//       both.printf("RX [%s]\n", rxdata.c_str());
//       both.printf("  RSSI: %.2f dBm\n", radio.getRSSI());
//       both.printf("  SNR: %.2f dB\n", radio.getSNR());
//     }
//     RADIOLIB_OR_HALT(radio.startReceive(RADIOLIB_SX126X_RX_TIMEOUT_INF));
//   }
// }

// Can't do Serial or display things here, takes too much time for the interrupt
void rx() {
  rxFlag = true;
}
