LibreHardwareMonitor library (used only for the optional CPU temperature on the "This PC" card)

These DLLs are copied unchanged from the official LibreHardwareMonitor v0.9.6 release
(LibreHardwareMonitor.zip, the .NET Framework build; SHA-256 of that zip:
086d9f1b5a99e643edc2cfaaac16051685b551e4c5ac0b32a57c58c0e529c001)
https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/tag/v0.9.6

LibreHardwareMonitorLib is licensed under the Mozilla Public License 2.0 (LICENSE-MPL-2.0.txt); its source is at the
link above. The other DLLs are its dependencies from the same release, under their own licenses (HidSharp: Apache-2.0;
System.* and Microsoft.Bcl.*: MIT, .NET Foundation; BlackSharp.Core, DiskInfoToolkit, RAMSPDToolkit-NDD: see their
projects linked from the LibreHardwareMonitor repository).

Swarm Hub loads them in Windows PowerShell only when "CPU temperature" is turned on in Settings -> This PC and
Swarm Hub runs as administrator. CPU sensors also need the PawnIO driver (https://pawnio.eu), installed separately.
Nothing is installed by Swarm Hub.
