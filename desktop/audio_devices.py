from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaDevices

app = QApplication([])

print("\n=== GELUIDSUITVOER ===")

for device in QMediaDevices.audioOutputs():
    print(device.description())

print("\n=== MICROFOONS ===")

for device in QMediaDevices.audioInputs():
    print(device.description())

print("\n=== STANDAARD UITVOER ===")
print(QMediaDevices.defaultAudioOutput().description())

print("\n=== STANDAARD MICROFOON ===")
print(QMediaDevices.defaultAudioInput().description())