# Mouse Browser 6.0.45 — Windows x64

Mouse ID, isolated account profiles, lightweight workspace sync and direct Flash
transfers are now available on Windows with the same user features as the Mac app.
Ordinary browsing does not require registration. Existing Windows profile, update
channel, app identity and internal executable name remain compatible.

Flash uses receiver consent and encrypted signaling; files travel directly between
devices. Free transfers are limited to 100 GB. There is no TURN/file relay, so some
NAT/firewall combinations cannot connect. The destination filesystem must support
hard links. Paid plans and email recovery are not implemented in this version.

The Windows installer is unsigned. Native CI tests cover installation, update and
profile preservation on two Windows runners. These do not claim physical-device,
WAN or terabyte transfer verification. Linux remains at 6.0.42.
