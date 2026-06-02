#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>

// TI-Driver Includes
#include "hw_types.h"
#include "hw_memmap.h"
#include "hw_ints.h"
#include "gpio.h"
#include "pin.h"
#include "game_pinmux.h"
#include "rom.h"
#include "rom_map.h"
#include "utils.h"
#include "adc.h"
#include "uart.h"
#include "prcm.h"
#include "common.h"
#include "uart_if.h"

// Joystick Parameters
#define ADC_MAX_VALUE       4095
#define ADC_CENTER_VALUE    2048
#define DEADZONE_THRESHOLD  410
#define ADC_READ_TIMEOUT    1000000

// --- GAME SESSION TRACKING ---
bool isGameActive = false;

void InitADC(void);
void InitButtons(void);
void PollButtons(void);

uint16_t ReadADCChannel(unsigned long ulChannel);
uint8_t ProcessJoystickAxis(uint16_t raw_value);

void main(void)
{
    InitTerm();
    ClearTerm();

    UART_PRINT("Initializing Wired USB Gamepad & AWS Pipeline...\r\n");

    InitADC();
    InitButtons();

    uint16_t rawX = 0;
    uint16_t rawY = 0;
    uint8_t scaledX = 127;
    uint8_t scaledY = 127;

    while(1)
    {
        rawX = ReadADCChannel(ADC_CH_1); // PIN_58
        rawY = ReadADCChannel(ADC_CH_3); // PIN_60

        scaledX = ProcessJoystickAxis(rawX);
        scaledY = ProcessJoystickAxis(rawY);

        UART_PRINT("Raw X: %4d | Raw Y: %4d  ==>  Scaled X: %3d | Scaled Y: %3d\r\n",
                   rawX, rawY, scaledX, scaledY);

        PollButtons();

        MAP_UtilsDelay(1200000);
    }
}

void InitButtons(void)
{
    MAP_PRCMPeripheralClkEnable(PRCM_GPIOA0, PRCM_RUN_MODE_CLK);

    // Button 1 (Fire) -> PIN_61 -> GPIOA0 pin 6
    MAP_PinTypeGPIO(PIN_61, PIN_MODE_0, false);
    MAP_GPIODirModeSet(GPIOA0_BASE, GPIO_PIN_6, GPIO_DIR_MODE_IN);
    MAP_PinConfigSet(PIN_61, PIN_STRENGTH_2MA, PIN_TYPE_STD_PU);

    // Button 2 (Start/Stop AWS Timer) -> PIN_62 -> GPIOA0 pin 7
    MAP_PinTypeGPIO(PIN_62, PIN_MODE_0, false);
    MAP_GPIODirModeSet(GPIOA0_BASE, GPIO_PIN_7, GPIO_DIR_MODE_IN);
    MAP_PinConfigSet(PIN_62, PIN_STRENGTH_2MA, PIN_TYPE_STD_PU);
}

void PollButtons(void)
{
    static int lastB1 = 1;
    static int lastB2 = 1;

    int b1 = MAP_GPIOPinRead(GPIOA0_BASE, GPIO_PIN_6) ? 1 : 0;
    int b2 = MAP_GPIOPinRead(GPIOA0_BASE, GPIO_PIN_7) ? 1 : 0;

    // --- BUTTON 1: PRIMARY FIRE ---
    if(b1 != lastB1)
    {
        if(b1 == 0) {
            UART_PRINT("Button 1 Pressed!\r\n");
        } else {
            UART_PRINT("Button 1 Released!\r\n");
        }
        lastB1 = b1;
    }

    // --- BUTTON 2: AWS SESSION CONTROL ---
    if(b2 != lastB2)
    {
        if(b2 == 0) {
            UART_PRINT("Button 2 Pressed!\r\n");
        } else {
            UART_PRINT("Button 2 Released!\r\n");
        }
        lastB2 = b2;
    }
}

void InitADC(void)
{
    MAP_PRCMPeripheralClkEnable(PRCM_ADC, PRCM_RUN_MODE_CLK);

    MAP_PinTypeADC(PIN_58, PIN_MODE_255); // ADC_CH_1
    MAP_PinTypeADC(PIN_60, PIN_MODE_255); // ADC_CH_3

    MAP_ADCEnable(ADC_BASE);
    MAP_ADCTimerConfig(ADC_BASE, 0x10000);
    MAP_ADCTimerEnable(ADC_BASE);

    MAP_ADCChannelEnable(ADC_BASE, ADC_CH_1);
    MAP_ADCChannelEnable(ADC_BASE, ADC_CH_3);
}

uint16_t ReadADCChannel(unsigned long ulChannel)
{
    unsigned long ulSampleRead;
    unsigned long timeout = ADC_READ_TIMEOUT;

    while(MAP_ADCFIFOLvlGet(ADC_BASE, ulChannel) > 0)
    {
        MAP_ADCFIFORead(ADC_BASE, ulChannel);
    }

    MAP_ADCChannelEnable(ADC_BASE, ulChannel);

    while(MAP_ADCFIFOLvlGet(ADC_BASE, ulChannel) == 0)
    {
        if(timeout-- == 0)
        {
            return ADC_CENTER_VALUE;
        }
    }

    ulSampleRead = MAP_ADCFIFORead(ADC_BASE, ulChannel);
    return (uint16_t)((ulSampleRead >> 2) & 0x0FFF);
}

uint8_t ProcessJoystickAxis(uint16_t raw_value)
{
    int32_t delta = (int32_t)raw_value - ADC_CENTER_VALUE;

    if(delta > -DEADZONE_THRESHOLD && delta < DEADZONE_THRESHOLD)
    {
        return 127; // Centered
    }

    uint32_t scaled = ((uint32_t)raw_value * 255) / ADC_MAX_VALUE;
    return (uint8_t)scaled;
}
