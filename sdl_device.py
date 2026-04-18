"""SDL device access layer.

Responsibility:
- Initialize and describe the active controller/joystick device.
- Expose normalized iterators for axes and buttons.
- Read accelerometer and gyroscope sensor samples.
"""

import ctypes
from dataclasses import dataclass

import sdl2


@dataclass
class SDLDeviceState:
    controller: object = None
    joystick: object = None
    controller_name: str = ""
    is_gamecontroller: bool = False
    has_accel: bool = False
    has_gyro: bool = False


def initialize_device():
    sdl2.SDL_Init(sdl2.SDL_INIT_GAMECONTROLLER | sdl2.SDL_INIT_JOYSTICK)

    device = SDLDeviceState()

    for i in range(sdl2.SDL_NumJoysticks()):
        if sdl2.SDL_IsGameController(i):
            device.controller = sdl2.SDL_GameControllerOpen(i)
            if device.controller:
                name_ptr = sdl2.SDL_GameControllerName(device.controller)
                device.controller_name = name_ptr.decode("utf-8") if name_ptr else "Unknown"
                device.is_gamecontroller = True
            break

    if device.is_gamecontroller and device.controller:
        if sdl2.SDL_GameControllerHasSensor(device.controller, sdl2.SDL_SENSOR_ACCEL):
            sdl2.SDL_GameControllerSetSensorEnabled(device.controller, sdl2.SDL_SENSOR_ACCEL, True)
            device.has_accel = True
            print("[Controller Link] Accelerometer enabled.")
        if sdl2.SDL_GameControllerHasSensor(device.controller, sdl2.SDL_SENSOR_GYRO):
            sdl2.SDL_GameControllerSetSensorEnabled(device.controller, sdl2.SDL_SENSOR_GYRO, True)
            device.has_gyro = True
            print("[Controller Link] Gyroscope enabled.")

    if not device.controller:
        if sdl2.SDL_NumJoysticks() > 0:
            device.joystick = sdl2.SDL_JoystickOpen(0)
            if device.joystick:
                name_ptr = sdl2.SDL_JoystickName(device.joystick)
                device.controller_name = name_ptr.decode("utf-8") if name_ptr else "Unknown"
            else:
                print("No joystick found.")
        else:
            print("No game controller or joystick found.")

    return device


def pump_events():
    sdl2.SDL_PumpEvents()


def iter_axis_values(device):
    if device.is_gamecontroller and device.controller:
        for axis in range(sdl2.SDL_CONTROLLER_AXIS_MAX):
            if sdl2.SDL_GameControllerHasAxis(device.controller, axis):
                name = sdl2.SDL_GameControllerGetStringForAxis(axis).decode("utf-8")
                raw = sdl2.SDL_GameControllerGetAxis(device.controller, axis)
                value = max(-1.0, min(1.0, raw / 32767.0))
                yield name, value
        return

    if device.joystick:
        num_axes = sdl2.SDL_JoystickNumAxes(device.joystick)
        for axis in range(num_axes):
            raw = sdl2.SDL_JoystickGetAxis(device.joystick, axis)
            value = max(-1.0, min(1.0, raw / 32767.0))
            yield axis, value


def iter_button_values(device):
    if device.is_gamecontroller and device.controller:
        for button in range(sdl2.SDL_CONTROLLER_BUTTON_MAX):
            if sdl2.SDL_GameControllerHasButton(device.controller, button):
                name = sdl2.SDL_GameControllerGetStringForButton(button).decode("utf-8")
                pressed = bool(sdl2.SDL_GameControllerGetButton(device.controller, button))
                yield name, pressed
        return

    if device.joystick:
        num_buttons = sdl2.SDL_JoystickNumButtons(device.joystick)
        for button in range(num_buttons):
            pressed = bool(sdl2.SDL_JoystickGetButton(device.joystick, button))
            yield button, pressed


def has_input_device(device):
    return bool((device.is_gamecontroller and device.controller) or device.joystick)


def read_motion_sensors(device):
    accel = None
    gyro = None

    if not (device.is_gamecontroller and device.controller):
        return accel, gyro

    sensor_data = (ctypes.c_float * 3)()

    if device.has_accel:
        ret = sdl2.SDL_GameControllerGetSensorData(
            device.controller, sdl2.SDL_SENSOR_ACCEL, sensor_data, 3
        )
        if ret == 0:
            accel = (float(sensor_data[0]), float(sensor_data[1]), float(sensor_data[2]))

    if device.has_gyro:
        ret = sdl2.SDL_GameControllerGetSensorData(
            device.controller, sdl2.SDL_SENSOR_GYRO, sensor_data, 3
        )
        if ret == 0:
            gyro = (float(sensor_data[0]), float(sensor_data[1]), float(sensor_data[2]))

    return accel, gyro
