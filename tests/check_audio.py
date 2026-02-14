import sounddevice as sd

print("Available audio devices:")
for i, dev in enumerate(sd.query_devices()):
    print(f"{i}: {dev['name']} - Input: {dev['max_input_channels']}, Output: {dev['max_output_channels']}")

print(f"\nDefault input device: {sd.default.device[0]}")
print(f"Default output device: {sd.default.device[1]}")
